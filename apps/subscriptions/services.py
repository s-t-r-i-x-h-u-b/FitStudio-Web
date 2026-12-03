from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.subscriptions.models import (
    ClientSubscription,
    Payment,
    SubscriptionFreeze,
    SubscriptionPlan,
)


def get_valid_subscription(client, session_date: date) -> ClientSubscription | None:
    """Возвращает активный незамороженный абонемент клиента на дату занятия."""
    qs = (
        ClientSubscription.objects.select_for_update()
        .select_related("plan")
        .filter(
            client=client,
            status=ClientSubscription.Status.ACTIVE,
            start_date__lte=session_date,
            end_date__gte=session_date,
        )
        .filter(Q(remaining_visits__isnull=True) | Q(remaining_visits__gt=0))
        .exclude(
            freezes__start_date__lte=session_date,
            freezes__end_date__gte=session_date,
        )
        .order_by("end_date")
    )
    return qs.first()


@transaction.atomic
def sell_subscription(
    client,
    plan: SubscriptionPlan,
    payment_method: str,
    start_date: date | None = None,
    amount: Decimal | None = None,
) -> tuple[ClientSubscription, Payment]:
    """Оформляет абонемент и фиксирует оплату в одной транзакции."""
    start = start_date or timezone.localdate()
    end = start + timedelta(days=plan.duration_days)
    visits = None if plan.plan_type == SubscriptionPlan.PlanType.UNLIMITED else (plan.visits_count or 1)
    pay_amount = amount if amount is not None else plan.price

    if pay_amount <= 0:
        raise ValidationError("Сумма оплаты должна быть больше нуля.")

    subscription = ClientSubscription.objects.create(
        client=client,
        plan=plan,
        start_date=start,
        end_date=end,
        remaining_visits=visits,
        status=ClientSubscription.Status.ACTIVE,
    )
    payment = Payment.objects.create(
        client=client,
        subscription=subscription,
        amount=pay_amount,
        payment_method=payment_method,
    )
    return subscription, payment


@transaction.atomic
def freeze_subscription(
    subscription_id: int,
    freeze_start: date,
    freeze_end: date,
    performed_by=None,
) -> SubscriptionFreeze:
    """Замораживает абонемент и продлевает его срок действия."""
    if freeze_end < freeze_start:
        raise ValidationError("Дата окончания заморозки не может быть раньше даты начала.")

    sub = (
        ClientSubscription.objects.select_for_update()
        .select_related("plan")
        .get(pk=subscription_id)
    )
    if sub.status not in (ClientSubscription.Status.ACTIVE, ClientSubscription.Status.FROZEN):
        raise ValidationError("Заморозка доступна только для активного абонемента.")

    requested_days = (freeze_end - freeze_start).days + 1
    already_used = sub.used_freeze_days
    if already_used + requested_days > sub.plan.max_freeze_days:
        raise ValidationError(
            f"Длительность заморозки превышает лимит тарифа "
            f"(доступно {max(0, sub.plan.max_freeze_days - already_used)} дн.)."
        )

    freeze = SubscriptionFreeze.objects.create(
        subscription=sub,
        start_date=freeze_start,
        end_date=freeze_end,
        created_by=performed_by,
    )
    sub.end_date = sub.end_date + timedelta(days=requested_days)
    today = timezone.localdate()
    if freeze_start <= today <= freeze_end:
        sub.status = ClientSubscription.Status.FROZEN
    sub.save(update_fields=["end_date", "status"])
    return freeze


@transaction.atomic
def deduct_visit(subscription_id: int) -> ClientSubscription:
    """Атомарно списывает 1 занятие с пакетного/разового абонемента."""
    sub = ClientSubscription.objects.select_for_update().get(pk=subscription_id)
    if sub.remaining_visits is None:
        return sub
    if sub.remaining_visits <= 0:
        raise ValidationError("На выбранном абонементе не осталось занятий для списания.")
    sub.remaining_visits -= 1
    if sub.remaining_visits == 0:
        sub.status = ClientSubscription.Status.EXHAUSTED
    sub.save(update_fields=["remaining_visits", "status"])
    return sub
