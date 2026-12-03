from django.db import models
from django.db.models import Q


class Hall(models.Model):
    name = models.CharField("Название зала", max_length=100, unique=True)
    max_capacity = models.PositiveSmallIntegerField("Максимальная вместимость")
    description = models.TextField("Описание", blank=True, default="")
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        db_table = "studio_hall"
        verbose_name = "Зал"
        verbose_name_plural = "Залы"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(max_capacity__gt=0),
                name="hall_positive_capacity",
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} (до {self.max_capacity} чел.)"


class Direction(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "Базовый", "Базовый"
        INTERMEDIATE = "Средний", "Средний"
        ADVANCED = "Продвинутый", "Продвинутый"
        ALL = "Любой", "Любой уровень"

    title = models.CharField("Название направления", max_length=100, unique=True)
    level = models.CharField(
        "Уровень сложности",
        max_length=20,
        choices=Level.choices,
        default=Level.ALL,
    )
    duration_minutes = models.PositiveSmallIntegerField("Длительность (мин.)", default=60)
    description = models.TextField("Описание", blank=True, default="")

    class Meta:
        db_table = "studio_direction"
        verbose_name = "Направление"
        verbose_name_plural = "Направления"
        ordering = ["title"]
        constraints = [
            models.CheckConstraint(
                condition=Q(duration_minutes__gt=0),
                name="direction_positive_duration",
            )
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.level})"


class TrialRequest(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Новая"
        CONTACTED = "contacted", "В работе"
        CONVERTED = "converted", "Записан"

    direction = models.ForeignKey(
        Direction,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trial_requests",
        verbose_name="Интересующее направление",
    )
    client_name = models.CharField("Имя клиента", max_length=120)
    phone = models.CharField("Телефон", max_length=20)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )
    created_at = models.DateTimeField("Дата заявки", auto_now_add=True)

    class Meta:
        db_table = "studio_trialrequest"
        verbose_name = "Заявка на пробное занятие"
        verbose_name_plural = "Заявки на пробные занятия"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self) -> str:
        return f"{self.client_name} ({self.phone}) — {self.get_status_display()}"
