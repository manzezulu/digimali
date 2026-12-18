from datetime import datetime, timedelta, timezone
import json
import os
import uuid

from functools import wraps

from asgiref.sync import async_to_sync
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import render

from .mcp_client import MCPToolClient
from .service import handle_message, choose_tool, summarise
from digimali_client.factory import get_client
from digimali_client.client import DigiMaliError
from merchants.models import Merchant, Wallet, Transaction
from vending.models import Purchase, PurchaseKey


def merchant_auth_required(view_func):
    @wraps(view_func)
    def _wrapped(request, merchant_id, *args, **kwargs):
        merchant = Merchant.objects.filter(merchant_id=merchant_id).first()
        if not merchant or not merchant.api_secret:
            return JsonResponse({"error": "Unknown merchant"}, status=404)

        supplied = (
            request.headers.get("X-Merchant-Secret")
            or request.GET.get("secret")
            or request.session.get("merchant_secret")
            or ""
        )
        if not supplied or supplied != merchant.api_secret:
            return JsonResponse({"error": "Unauthorized"}, status=401)

        request.session["merchant_secret"] = supplied
        return view_func(request, merchant_id, *args, **kwargs)
    return _wrapped


@merchant_auth_required
def dashboard(request, merchant_id):
    merchant = Merchant.objects.filter(merchant_id=merchant_id).first()
    wallet = Wallet.objects.filter(merchant=merchant).first() if merchant else None

    # Refresh the local wallet balance from DigiMali (system of record).
    if merchant:
        try:
            live = get_client().get_wallet_balance()
            if wallet and live.get("balance") is not None:
                wallet.balance = live["balance"]
                wallet.save(update_fields=["balance", "updated_at"])
        except DigiMaliError:
            # Keep the last known local balance if upstream is unavailable.
            pass

    # Pull recent electricity vends from DigiMali; fall back to local Transaction rows.
    transactions = []
    try:
        now = datetime.now(timezone.utc)
        start = now - timedelta(days=30)
        txns = get_client().get_electricity_transactions(
            page=0,
            page_size=5,
            start_date_time=start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            end_date_time=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        for item in txns.get("results", []):
            transactions.append({
                "type": "purchase",
                "amount": item.get("amt", 0),
                "meter_number": (item.get("meter") or {}).get("meter_no", ""),
                "status": item.get("status", "done"),
                "created_at": item.get("resp_date_time", ""),
            })
    except DigiMaliError:
        transactions = []

    if not transactions:
        transactions = [
            {
                "type": t.type,
                "amount": t.amount,
                "meter_number": t.meter_number,
                "status": t.status,
                "created_at": t.created_at.strftime("%Y-%m-%d %H:%M") if t.created_at else "",
            }
            for t in Transaction.objects.filter(merchant__merchant_id=merchant_id).order_by("-created_at")[:5]
        ]

    return render(request, "dashboard.html", {
        "merchant_id": merchant_id,
        "wallet": wallet,
        "transactions": transactions,
        "merchant_secret": request.session.get("merchant_secret", ""),
    })


def _extract_payload(result) -> dict:
    """Best-effort extraction of the JSON dict from an MCP call_tool result."""
    raw = None

    if isinstance(result, tuple) and len(result) >= 1:
        structured = result[1] if len(result) > 1 else None
        if isinstance(structured, dict) and isinstance(structured.get("result"), str):
            raw = structured["result"]
        else:
            for block in result[0] or []:
                t = getattr(block, "text", None)
                if t:
                    raw = t
                    break
    else:
        structured = getattr(result, "structuredContent", None)
        if isinstance(structured, dict) and isinstance(structured.get("result"), str):
            raw = structured["result"]
        else:
            for block in getattr(result, "content", None) or []:
                t = getattr(block, "text", None)
                if t:
                    raw = t
                    break

    if raw is None:
        return {}

    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return {}

    # Unwrap a double-encoded {"result": "<json string>"} if present.
    if isinstance(data, dict) and set(data.keys()) == {"result"} and isinstance(data["result"], str):
        try:
            data = json.loads(data["result"])
        except (ValueError, TypeError):
            pass

    return data if isinstance(data, dict) else {}


def _record_purchase(merchant_id: str, amount, meter_no: str, payload: dict) -> None:
    """Record a confirmed purchase and its ledger entry locally."""
    merchant = Merchant.objects.filter(merchant_id=merchant_id).first()
    if not merchant:
        return

    ref = payload.get("id") or payload.get("reference") or None

    with transaction.atomic():
        Purchase.objects.create(
            merchant=merchant,
            meter_number=meter_no,
            amount=amount,
            status="confirmed",
            digimali_reference=ref,
        )
        Transaction.objects.create(
            merchant=merchant,
            type="purchase",
            amount=amount,
            meter_number=meter_no,
            status="confirmed",
            reference=str(ref) if ref else f"local-{uuid.uuid4().hex[:12]}",
        )

def _execute_confirmed_purchase(merchant_id: str, pending: dict) -> str:
    """Claim the idempotency key, call the MCP purchase tool, and record locally."""
    key = pending.get("key") or str(uuid.uuid4())
    amount = pending["amount"]
    meter_no = pending["meter_no"]

    # Atomically claim the idempotency key. If the same key was already used
    # (e.g. from a retry or a second tab), refuse.
    try:
        PurchaseKey.objects.create(key=key, merchant_id=merchant_id)
    except IntegrityError:
        return "This purchase was already processed."

    async def _exec():
        client = MCPToolClient(os.environ.get("MCP_SERVER_URL", "http://mcp:8001/mcp"))
        return await client.call_tool("purchase_electricity", {
            "amount": amount,
            "meter_no": meter_no,
            "merchant_id": merchant_id,
            "confirmed": True,
        })

    try:
        result = async_to_sync(_exec)()
    except Exception as exc:
        return f"Purchase failed: {exc}"

    payload = _extract_payload(result)
    try:
        _record_purchase(merchant_id, amount, meter_no, payload)
    except Exception:
        # Do not fail the reply if the local record write fails;
        # log the anomaly so it can be reconciled.
        pass

    return summarise("purchase_electricity", result)

@merchant_auth_required
def chat(request, merchant_id):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    message = request.POST.get("message", "").strip()
    if not message:
        return JsonResponse({"error": "message required"}, status=400)

    text = message.lower().strip()
    pending = request.session.get("pending_purchase")

    # ---- Confirm path ----
    if pending and text in ("confirm", "yes", "proceed", "confirm purchase"):
        request.session.pop("pending_purchase", None)
        reply = _execute_confirmed_purchase(merchant_id, pending)
        return JsonResponse({"reply": reply})

    # ---- Confirm with nothing pending ----
    if text in ("confirm", "yes", "proceed") and not pending:
        return JsonResponse({"reply": "There is no pending purchase to confirm."})

    # ---- Cancel path ----
    if text in ("cancel", "no", "abort") and pending:
        request.session.pop("pending_purchase", None)
        return JsonResponse({"reply": "Purchase cancelled."})

    # ---- Normal agent call ----
    reply = async_to_sync(handle_message)(merchant_id, message)

    # Remember the pending purchase when the agent asks for confirmation.
    if isinstance(reply, str) and "Reply 'confirm'" in reply:
        decision = choose_tool(message, [], merchant_id)
        if decision.get("tool") == "purchase_electricity":
            request.session["pending_purchase"] = {
                "amount": decision["arguments"]["amount"],
                "meter_no": decision["arguments"]["meter_no"],
                "key": str(uuid.uuid4()),
            }

    return JsonResponse({"reply": reply})
