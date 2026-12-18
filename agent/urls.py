from django.urls import path
from . import views

urlpatterns = [
    path("merchants/<str:merchant_id>/", views.dashboard, name="dashboard"),
    path("merchants/<str:merchant_id>/chat/", views.chat, name="chat"),
]
