from django.contrib import admin
from apps.subscriptions.models import (
    ClientSubscription,
    Payment,
    SubscriptionFreeze,
    SubscriptionPlan,
)


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "plan_type", "visits_count", "duration_days", "price", "is_active")
    list_filter = ("plan_type", "is_active")


@admin.register(ClientSubscription)
class ClientSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("client", "plan", "start_date", "end_date", "remaining_visits", "status")
    list_filter = ("status", "plan")
    search_fields = ("client__full_name", "client__email")


@admin.register(SubscriptionFreeze)
class SubscriptionFreezeAdmin(admin.ModelAdmin):
    list_display = ("subscription", "start_date", "end_date", "created_by")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("client", "subscription", "amount", "payment_method", "paid_at")
    list_filter = ("payment_method", "paid_at")
