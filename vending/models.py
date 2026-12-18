from django.db import models

# database models here.


class Purchase(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('failed', 'Failed'),
    ]

    merchant = models.ForeignKey(
        'merchants.Merchant',
        on_delete=models.CASCADE,
        related_name='purchases',
    )
    meter_number = models.CharField(max_length=64)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default='pending',
    )
    digimali_reference = models.CharField(max_length=128, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class PurchaseKey(models.Model):
    key = models.CharField(max_length=64, unique=True)
    merchant_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
