from decimal import Decimal
import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from merchants.models import Merchant, Wallet


@pytest.mark.django_db
def test_wallet_balance_view():
    m = Merchant.objects.create(
        merchant_id="M9", name="T", email="t@e.com"
    )
    Wallet.objects.create(
        merchant=m, balance=Decimal("1000.00"), currency="ZAR"
    )
    client = APIClient()
    response = client.get(reverse("wallet_balance", args=["M9"]))
    assert response.status_code == 200
    assert response.json()["balance"] == "1000.00"
