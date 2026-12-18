from django.db import models

# database models here


class Merchant(models.Model):
    merchant_id = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    email = models.EmailField()
    api_secret = models.CharField(max_length=64, blank=True) #per-merchant key
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.merchant_id})"


class Wallet(models.Model):
    merchant = models.OneToOneField(
        Merchant, on_delete=models.CASCADE, related_name="wallet"
    )
    balance = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="ZAR")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(balance__gte=0),
                name="wallet_balance_non_negative",
),
        ]


class Transaction(models.Model):
    TYPE_CHOICES = [('credit', 'Credit'), ('debit', 'Debit'),
                    ('purchase', 'Purchase')]
    STATUS_CHOICES = [('pending', 'Pending'), ('confirmed', 'Confirmed'),
                      ('failed', 'Failed')]

    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE,
                                 related_name='transactions')
    type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    meter_number = models.CharField(max_length=64,
                                    null=True, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES,
                              default='pending')
    reference = models.CharField(max_length=128, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
