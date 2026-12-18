from django.shortcuts import render

# views created here
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import Wallet, Transaction
from .serializers import WalletSerializer, TransactionSerializer
from digimali_client.factory import get_client
from digimali_client.client import DigiMaliError


@api_view(["GET"])
def merchant_profile(request, merchant_id):
    try:
        return Response(get_client().get_merchant_profile())
    except DigiMaliError as exc:
        return Response(
            {"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY
        )


@api_view(["GET"])
def wallet_balance(request, merchant_id):
    try:
        wallet = Wallet.objects.get(merchant__merchant_id=merchant_id)
    except Wallet.DoesNotExist:
        return Response(
            {"error": "Wallet not found"},
            status=status.HTTP_404_NOT_FOUND,
        )
    return Response(WalletSerializer(wallet).data)


@api_view(["GET"])
def transaction_history(request, merchant_id):
    limit = int(request.query_params.get("limit", 10))
    qs = Transaction.objects.filter(merchant__merchant_id=merchant_id)[:limit]
    return Response(TransactionSerializer(qs, many=True).data)
