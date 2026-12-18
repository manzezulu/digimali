from decimal import Decimal
from django.db import transaction
from merchants.models import Merchant, Transaction
from vending.models import Purchase
from digimali_client.factory import get_client
from digimali_client.client import DigiMaliError


class PurchaseError(Exception):
    pass


def validate_purchase(
    merchant_id: str, amount: Decimal, meter_number: str
) -> dict:
    if amount <= 0:
        raise PurchaseError("Amount must be positive")
    upstream = get_client().validate_purchase(
        merchant_id, float(amount), meter_number
    )
    return {"can_proceed": bool(upstream.get("approved")), "detail": upstream}


def execute_purchase(
    merchant_id: str, amount: Decimal, meter_number: str, confirmed: bool
) -> dict:
    if not confirmed:
        raise PurchaseError("Purchase must be explicitly confirmed")
    if amount <= 0:
        raise PurchaseError("Amount must be positive")

    merchant = Merchant.objects.get(merchant_id=merchant_id)

    with transaction.atomic():
        purchase = Purchase.objects.create(
            merchant=merchant,
            meter_number=meter_number,
            amount=amount,
            status="pending",
        )
        try:
            result = get_client().purchase_electricity(
                merchant_id, float(amount), meter_number
            )
        except DigiMaliError as exc:
            purchase.status = "failed"
            purchase.save(update_fields=["status"])
            raise PurchaseError(f"Upstream purchase failed: {exc}") from exc

        purchase.status = "confirmed"
        purchase.digimali_reference = str(result.get("reference", ""))
        purchase.save(update_fields=["status", "digimali_reference"])

        Transaction.objects.create(
            merchant=merchant,
            type="purchase",
            amount=amount,
            meter_number=meter_number,
            status="confirmed",
            reference=purchase.digimali_reference or f"local-{purchase.id}",
        )

    return {
        "purchase_id": purchase.id,
        "reference": purchase.digimali_reference,
        "status": purchase.status,
    }
