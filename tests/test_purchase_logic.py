from decimal import Decimal

import pytest

from merchants.models import Merchant
from vending.services import (
    PurchaseError,
    execute_purchase,
    validate_purchase,
)


@pytest.mark.django_db
def test_requires_confirmation():
    Merchant.objects.create(
        merchant_id="M1", name="T", email="t@e.com"
    )
    with pytest.raises(PurchaseError, match="confirmed"):
        execute_purchase(
            "M1", Decimal("200.00"), "12345678901", confirmed=False
        )


@pytest.mark.django_db
def test_rejects_zero_amount():
    Merchant.objects.create(
        merchant_id="M2", name="T", email="t@e.com"
    )
    with pytest.raises(PurchaseError, match="positive"):
        execute_purchase(
            "M2", Decimal("0"), "12345678901", confirmed=True
        )


@pytest.mark.django_db
def test_validate_rejects_negative():
    with pytest.raises(PurchaseError, match="positive"):
        validate_purchase(
            "M3", Decimal("-5"), "12345678901"
        )
