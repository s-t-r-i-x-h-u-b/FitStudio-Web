from django.urls import path
from apps.subscriptions.views import (
    ClientDetailView,
    ClientManageView,
    FreezeSubscriptionView,
    SellSubscriptionView,
)

app_name = "subscriptions"

urlpatterns = [
    path("clients/", ClientManageView.as_view(), name="clients"),
    path("clients/<int:pk>/", ClientDetailView.as_view(), name="client_detail"),
    path("clients/<int:client_id>/sell/", SellSubscriptionView.as_view(), name="sell"),
    path("subscriptions/<int:subscription_id>/freeze/", FreezeSubscriptionView.as_view(), name="freeze"),
]
