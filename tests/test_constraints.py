from decimal import Decimal

import pytest
from django.db import IntegrityError

from merchants.models import Merchant, Wallet
from vending.models import Purchase, PurchaseKey


@pytest.mark.django_db
def test_wallet_one_per_merchant():
    m = Merchant.objects.create(merchant_id="M1", name="T", email="t@e.com", api_secret="s")
    Wallet.objects.create(merchant=m, balance=Decimal("100"))
    with pytest.raises(IntegrityError):
        Wallet.objects.create(merchant=m, balance=Decimal("200"))


@pytest.mark.django_db
def test_wallet_balance_non_negative():
    m = Merchant.objects.create(merchant_id="M2", name="T", email="t@e.com", api_secret="s")
    with pytest.raises(IntegrityError):
        Wallet.objects.create(merchant=m, balance=Decimal("-1"))


@pytest.mark.django_db
def test_purchase_status_valid():
    m = Merchant.objects.create(merchant_id="M3", name="T", email="t@e.com", api_secret="s")
    with pytest.raises(IntegrityError):
        Purchase.objects.create(
            merchant=m,
            meter_number="02378989876",
            amount=Decimal("200"),
            status="bogus",
            digimali_reference=None,
        )


@pytest.mark.django_db
def test_purchase_key_unique():
    PurchaseKey.objects.create(key="k1", merchant_id="m1")
    with pytest.raises(IntegrityError):
        PurchaseKey.objects.create(key="k1", merchant_id="m1")
