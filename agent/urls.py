from django.urls import path
from . import views

urlpatterns = [
    path("merchant/<str:merchant_id>/", views.dashboard, name="dashboard"),
    path("merchant/<str:merchant_id>/chat/", views.chat, name="chat"),
]
