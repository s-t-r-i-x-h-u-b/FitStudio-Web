from django.contrib import admin
from apps.schedule.models import Booking, TrainingSession, WaitlistEntry


@admin.register(TrainingSession)
class TrainingSessionAdmin(admin.ModelAdmin):
    list_display = ("direction", "trainer", "hall", "start_time", "capacity", "status")
    list_filter = ("status", "hall", "direction", "trainer")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("session", "client", "status", "is_deducted", "created_at")
    list_filter = ("status", "is_deducted")


@admin.register(WaitlistEntry)
class WaitlistEntryAdmin(admin.ModelAdmin):
    list_display = ("session", "client", "created_at", "is_promoted")
    list_filter = ("is_promoted",)
