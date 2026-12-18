import os
from decimal import Decimal
from django.core.management.base import BaseCommand
from merchants.models import Merchant, Wallet


class Command(BaseCommand):
    help = (
        "Seed the local Merchant and Wallet from the DigiMali "
        "sandbox credentials."
    )

    def handle(self, *args, **options):
        merchant, _ = Merchant.objects.get_or_create(
            merchant_id=os.environ["DIGIMALI_USER_ID"],
            defaults={
                "name": os.environ.get("DIGIMALI_LAST_NAME", "Merchant 16"),
                "email": os.environ.get(
                    "DIGIMALI_EMAIL", "merchant16@digisquad.co.za"
                ),
            },
        )
        Wallet.objects.get_or_create(
            merchant=merchant,
            defaults={"balance": Decimal("1000000.00"), "currency": "ZAR"},
        )
        self.stdout.write(
            self.style.SUCCESS("Seeded sandbox merchant and wallet.")
        )
        