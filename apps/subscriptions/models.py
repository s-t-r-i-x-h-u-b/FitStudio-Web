from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class SubscriptionPlan(models.Model):
    class PlanType(models.TextChoices):
        SINGLE = "single", "Разовое посещение"
        PACK = "pack", "Пакет занятий"
        UNLIMITED = "unlimited", "Безлимитный"

    name = models.CharField("Название тарифа", max_length=120, unique=True)
    plan_type = models.CharField(
        "Тип тарифа",
        max_length=16,
        choices=PlanType.choices,
        default=PlanType.PACK,
    )
    visits_count = models.PositiveSmallIntegerField(
        "Количество занятий",
        null=True,
        blank=True,
        help_text="Оставьте пустым для безлимитного тарифа.",
    )
    duration_days = models.PositiveSmallIntegerField("Срок действия (дней)", default=30)
    price = models.DecimalField("Стоимость (руб.)", max_digits=10, decimal_places=2)
    max_freeze_days = models.PositiveSmallIntegerField("Лимит заморозки (дней)", default=7)
    is_active = models.BooleanField("Доступен к продаже", default=True)

    class Meta:
        db_table = "subscriptions_plan"
        verbose_name = "Тариф абонемента"
        verbose_name_plural = "Тарифы абонементов"
        ordering = ["price"]
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0), name="plan_non_negative_price"),
            models.CheckConstraint(condition=Q(duration_days__gt=0), name="plan_positive_duration"),
        ]

    def __str__(self) -> str:
        return f"{self.name} — {self.price} руб."


class ClientSubscription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Активен"
        FROZEN = "frozen", "Заморожен"
        EXPIRED = "expired", "Истёк срок"
        EXHAUSTED = "exhausted", "Исчерпан"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscriptions",
        verbose_name="Клиент",
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name="client_subscriptions",
        verbose_name="Тариф",
    )
    start_date = models.DateField("Дата начала")
    end_date = models.DateField("Дата окончания")
    remaining_visits = models.PositiveSmallIntegerField(
        "Остаток занятий",
        null=True,
        blank=True,
    )
    status = models.CharField(
        "Статус",
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        db_table = "subscriptions_subscription"
        verbose_name = "Абонемент клиента"
        verbose_name_plural = "Абонементы клиентов"
        ordering = ["-end_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F("start_date")),
                name="subscription_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"{self.client.full_name} — {self.plan.name} ({self.get_status_display()})"

    @property
    def used_freeze_days(self) -> int:
        total = 0
        for fr in self.freezes.all():
            total += (fr.end_date - fr.start_date).days + 1
        return total


class SubscriptionFreeze(models.Model):
    subscription = models.ForeignKey(
        ClientSubscription,
        on_delete=models.CASCADE,
        related_name="freezes",
        verbose_name="Абонемент",
    )
    start_date = models.DateField("Начало заморозки")
    end_date = models.DateField("Окончание заморозки")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_freezes",
        verbose_name="Оформил",
    )
    created_at = models.DateTimeField("Дата оформления", auto_now_add=True)

    class Meta:
        db_table = "subscriptions_freeze"
        verbose_name = "Заморозка абонемента"
        verbose_name_plural = "Заморозки абонементов"
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F("start_date")),
                name="freeze_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"Заморозка #{self.subscription_id}: {self.start_date} – {self.end_date}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Наличные"
        CARD = "card", "Банковская карта"
        TRANSFER = "transfer", "Безналичный перевод"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name="Клиент",
    )
    subscription = models.ForeignKey(
        ClientSubscription,
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name="Абонемент",
    )
    amount = models.DecimalField("Сумма (руб.)", max_digits=10, decimal_places=2)
    payment_method = models.CharField(
        "Способ оплаты",
        max_length=16,
        choices=Method.choices,
        default=Method.CARD,
    )
    paid_at = models.DateTimeField("Дата и время оплаты", default=timezone.now)

    class Meta:
        db_table = "subscriptions_payment"
        verbose_name = "Платёж"
        verbose_name_plural = "Платежи"
        ordering = ["-paid_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="payment_positive_amount")
        ]

    def __str__(self) -> str:
        return f"{self.client.full_name}: {self.amount} руб. ({self.get_payment_method_display()})"
