from django.conf import settings
from django.db import models
from django.db.models import Q


class TrainingSession(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Запланировано"
        COMPLETED = "completed", "Проведено"
        CANCELED = "canceled", "Отменено"

    direction = models.ForeignKey(
        "studio.Direction",
        on_delete=models.PROTECT,
        related_name="sessions",
        verbose_name="Направление",
    )
    trainer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="trainer_sessions",
        verbose_name="Тренер",
    )
    hall = models.ForeignKey(
        "studio.Hall",
        on_delete=models.PROTECT,
        related_name="sessions",
        verbose_name="Зал",
    )
    start_time = models.DateTimeField("Начало занятия", db_index=True)
    end_time = models.DateTimeField("Окончание занятия")
    capacity = models.PositiveSmallIntegerField("Лимит участников")
    cancel_deadline_hours = models.PositiveSmallIntegerField(
        "Порог бесплатной отмены (ч.)",
        default=6,
    )
    status = models.CharField(
        "Статус",
        max_length=16,
        choices=Status.choices,
        default=Status.SCHEDULED,
    )

    class Meta:
        db_table = "schedule_session"
        verbose_name = "Тренировочное занятие"
        verbose_name_plural = "Тренировочные занятия"
        ordering = ["start_time"]
        indexes = [models.Index(fields=["start_time", "status"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=models.F("start_time")),
                name="session_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(capacity__gt=0),
                name="session_positive_capacity",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.direction.title} ({self.start_time:%d.%m.%Y %H:%M}) — {self.hall.name}"


class Booking(models.Model):
    class Status(models.TextChoices):
        BOOKED = "booked", "Записан"
        ATTENDED = "attended", "Присутствовал"
        NO_SHOW = "no_show", "Не явился"
        CANCELED = "canceled", "Отменено вовремя"
        LATE_CANCEL = "late_cancel", "Поздняя отмена"

    session = models.ForeignKey(
        TrainingSession,
        on_delete=models.CASCADE,
        related_name="bookings",
        verbose_name="Занятие",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookings",
        verbose_name="Клиент",
    )
    subscription = models.ForeignKey(
        "subscriptions.ClientSubscription",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
        verbose_name="Абонемент",
    )
    status = models.CharField(
        "Статус",
        max_length=16,
        choices=Status.choices,
        default=Status.BOOKED,
    )
    is_deducted = models.BooleanField("Занятие списано", default=False)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        db_table = "schedule_booking"
        verbose_name = "Бронирование"
        verbose_name_plural = "Бронирования"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "client"],
                condition=Q(status="booked"),
                name="unique_active_booking_per_session",
            )
        ]

    def __str__(self) -> str:
        return f"{self.client.full_name} → {self.session} [{self.get_status_display()}]"


class WaitlistEntry(models.Model):
    session = models.ForeignKey(
        TrainingSession,
        on_delete=models.CASCADE,
        related_name="waitlist_entries",
        verbose_name="Занятие",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="waitlist_entries",
        verbose_name="Клиент",
    )
    created_at = models.DateTimeField("Время постановки в очередь", auto_now_add=True)
    is_promoted = models.BooleanField("Переведён в основной состав", default=False)

    class Meta:
        db_table = "schedule_waitlist"
        verbose_name = "Запись листа ожидания"
        verbose_name_plural = "Лист ожидания"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "client"],
                name="unique_waitlist_entry_per_session",
            )
        ]

    def __str__(self) -> str:
        return f"Очередь: {self.client.full_name} → {self.session}"
