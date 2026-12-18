from decimal import Decimal
import pytest  # ignore
from merchants.models import Merchant, Wallet, Transaction


@pytest.mark.django_db
def test_wallet_balance_is_exact_decimal():
    m = Merchant.objects.create(merchant_id="M1", name="T", email="t@e.com")
    w = Wallet.objects.create(merchant=m, balance=Decimal("1000000.00"))
    assert w.balance == Decimal("1000000.00")


@pytest.mark.django_db
def test_transaction_reference_is_unique():
    m = Merchant.objects.create(merchant_id="M2", name="T", email="t@e.com")
    Transaction.objects.create(
        merchant=m,
        type="purchase",
        amount=Decimal("200.00"),
        reference="ref-1",
    )
    with pytest.raises(Exception):
        Transaction.objects.create(
            merchant=m,
            type="purchase",
            amount=Decimal("200.00"),
            reference="ref-1",
        )
