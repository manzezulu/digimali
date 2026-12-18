import os
import secrets
from decimal import Decimal
from django.core.management.base import BaseCommand
from merchants.models import Merchant, Wallet


class Command(BaseCommand):
    help = "Seed the local Merchant and Wallet from the DigiMali sandbox credentials."

    def handle(self, *args, **options):
        merchant, created = Merchant.objects.get_or_create(
            merchant_id=os.environ["DIGIMALI_USER_ID"],
            defaults={
                "name": os.environ.get("DIGIMALI_LAST_NAME", "Sandbox Merchant"),
                "email": os.environ.get("DIGIMALI_EMAIL", "sandbox@example.com"),
                "api_secret": secrets.token_urlsafe(32),
            },
        )
        if not merchant.api_secret:
            merchant.api_secret = secrets.token_urlsafe(32)
            merchant.save(update_fields=["api_secret"])

        Wallet.objects.get_or_create(
            merchant=merchant,
            defaults={"balance": Decimal("1000000.00"), "currency": "ZAR"},
        )

        self.stdout.write(self.style.SUCCESS(
            f"Merchant ID:     {merchant.merchant_id}\n"
            f"Merchant secret: {merchant.api_secret}\n"
            f"Open: http://localhost:8000/merchants/{merchant.merchant_id}/?secret={merchant.api_secret}"
        ))