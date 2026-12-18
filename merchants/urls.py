from django.urls import path
from . import views

urlpatterns = [
    path(
        "merchants/<str:merchant_id>/profile/",
        views.merchant_profile,
        name="merchant_profile",
    ),
    path(
        "merchants/<str:merchant_id>/wallet/",
        views.wallet_balance,
        name="wallet_balance",
    ),
    path(
        "merchants/<str:merchant_id>/transactions/",
        views.transaction_history,
        name="transaction_history",
    ),
]
