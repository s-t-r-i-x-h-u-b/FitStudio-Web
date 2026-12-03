from django.contrib import admin
from apps.studio.models import Direction, Hall, TrialRequest


@admin.register(Hall)
class HallAdmin(admin.ModelAdmin):
    list_display = ("name", "max_capacity", "is_active")
    list_filter = ("is_active",)


@admin.register(Direction)
class DirectionAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "duration_minutes")
    list_filter = ("level",)


@admin.register(TrialRequest)
class TrialRequestAdmin(admin.ModelAdmin):
    list_display = ("client_name", "phone", "direction", "status", "created_at")
    list_filter = ("status", "direction")
