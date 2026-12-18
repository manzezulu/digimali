from django.shortcuts import render
from django.http import JsonResponse
from asgiref.sync import async_to_sync
from .service import handle_message
from merchants.models import Wallet, Transaction


def dashboard(request, merchant_id):
    wallet = Wallet.objects.filter(merchant__merchant_id=merchant_id).first()
    transactions = Transaction.objects.filter(merchant__merchant_id=merchant_id)[:5]
    return render(request, "dashboard.html", {
        "merchant_id": merchant_id, "wallet": wallet, "transactions": transactions,
    })


def chat(request, merchant_id):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    message = request.POST.get("message", "").strip()
    if not message:
        return JsonResponse({"error": "message required"}, status=400)
    reply = async_to_sync(handle_message)(merchant_id, message)
    return JsonResponse({"reply": reply})
