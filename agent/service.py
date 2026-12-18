import json
import os
import re
from .mcp_client import MCPToolClient

MCP_URL = os.environ.get("MCP_SERVER_URL", "http://mcp:8001/mcp")


def choose_tool(message: str, tools, merchant_id: str) -> dict:
    text = message.lower().strip()

    # Confirmation branch for paid purchases
    if text in ("confirm", "yes", "proceed", "confirm purchase"):
        return {
            "tool": "purchase_electricity",
            "arguments": {
                "amount": 200.0,
                "meter_no": "02378989876",
                "merchant_id": merchant_id,
                "confirmed": True,
            },
        }
    m = re.search(r"r\s*(\d+(?:\.\d+)?)", text)
    amount = float(m.group(1)) if m else None
    mm = re.search(r"\b(\d{11})\b", text)
    meter_no = mm.group(1) if mm else None

    if "afford" in text or "validate" in text or "can i" in text:
        return {"tool": "validate_purchase",
                "arguments": {"amount": amount if amount is not None else 500.0,
                              "meter_no": meter_no or "02378989876"}}

    if "purchase" in text or "buy" in text or "vend" in text:
        return {"tool": "purchase_electricity",
                "arguments": {"amount": amount if amount is not None else 200.0,
                              "meter_no": meter_no or "02378989876",
                              "merchant_id": merchant_id,
                              "confirmed": False}}

    if "transaction" in text or "history" in text or "last" in text:
        return {"tool": "get_transaction_history", "arguments": {"page_size": 5}}

    if "profile" in text or "account" in text or "merchant" in text:
        return {"tool": "get_merchant_profile", "arguments": {}}

    return {"tool": "get_wallet_balance", "arguments": {}}


def summarise(tool_name: str, result) -> str:
    """Return clean, readable text for the merchant."""
    # Extract the JSON string from any shape
    raw = None
    if isinstance(result, tuple) and len(result) == 2:
        content_blocks, structured = result
        if isinstance(structured, dict) and "result" in structured and isinstance(structured["result"], str):
            raw = structured["result"]
        else:
            for block in content_blocks or []:
                text = getattr(block, "text", None)
                if text:
                    raw = text
                    break
    else:
        structured = getattr(result, "structuredContent", None)
        if isinstance(structured, dict) and "result" in structured and isinstance(structured["result"], str):
            raw = structured["result"]
        else:
            for block in getattr(result, "content", None) or []:
                text = getattr(block, "text", None)
                if text:
                    raw = text
                    break

    if raw is None:
        return f"Tool {tool_name} returned no content"

    # Parse the JSON string
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return raw

    # Unwrap double-encoded {"result": "<json>"} if present
    if isinstance(data, dict) and set(data.keys()) == {"result"} and isinstance(data["result"], str):
        try:
            data = json.loads(data["result"])
        except (ValueError, TypeError):
            pass

    return _format_tool_result(tool_name, data)



async def handle_message(merchant_id: str, message: str) -> str:
    client = MCPToolClient(MCP_URL)
    tools = await client.list_tools()

    decision = choose_tool(message, tools, merchant_id)
    tool_name = decision["tool"]
    arguments = decision["arguments"]

    # Confirmation gate for paid purchases
    if tool_name == "purchase_electricity" and not arguments.get("confirmed", False):
        return (
            f"I can purchase R{arguments['amount']:.2f} of electricity for meter "
            f"{arguments['meter_no']}. Reply 'confirm' to proceed."
        )

    try:
        result = await client.call_tool(tool_name, arguments)
    except Exception as exc:
        return f"Tool call failed: {exc}"

    return summarise(tool_name, result)

def _format_tool_result(tool_name: str, data: dict) -> str:
    if tool_name == "get_wallet_balance" and data.get("balance") is not None:
        updated = data.get("last_updated_time", "")
        line = f"Your wallet balance is {data['balance']:,.2f} ZAR."
        return line + (f" Last updated: {updated}" if updated else "")

    if tool_name == "get_merchant_profile":
        name = " ".join(p for p in (data.get("first_name"), data.get("last_name")) if p).strip()
        email = data.get("email", "")
        wallets = data.get("wallets") or []
        bal = wallets[0].get("balance") if wallets else None
        lines = [f"Merchant: {name or '—'}"]
        lines.append(f"Email: {email or '—'}")
        if bal is not None:
            lines.append(f"Wallet balance: {bal:,.2f} ZAR")
        return "\n".join(lines)

    if tool_name == "validate_purchase":
        if data.get("approved"):
            return f"Approved. {data.get('reason', 'ok')}. Balance: {data.get('balance')} ZAR."
        return f"Not approved: {data.get('reason', 'unknown')}."

    if tool_name == "purchase_electricity":
        lines = [f"Purchase {data.get('status', 'unknown')}."]
        if data.get("amt") is not None:
            lines.append(f"Amount: {data['amt']:,.2f} ZAR")
        if data.get("id"):
            lines.append(f"Reference: {data['id']}")
        for t in data.get("tokens") or []:
            lines.append(f"Token: {t.get('value', '—')} ({t.get('units', '—')} {t.get('unit_type', '')})")
        return "\n".join(lines)

    if tool_name == "get_transaction_history":
        results = data.get("results") or []
        count = data.get("count", len(results))
        if not results:
            return "No recent electricity transactions found."
        lines = [f"Found {count} transaction(s):"]
        for r in results[:5]:
            amt = r.get("amt") or r.get("amount", "—")
            status = r.get("status", "—")
            dt = r.get("resp_date_time", "")
            meter = (r.get("meter") or {}).get("meter_no", "")
            lines.append(f"• {amt} ZAR — {status} — {dt} {('(' + meter + ')') if meter else ''}".strip())
        return "\n".join(lines)

    return json.dumps(data, indent=2, ensure_ascii=False)
