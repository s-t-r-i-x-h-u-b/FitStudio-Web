from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.schedule.models import Booking, TrainingSession, WaitlistEntry
from apps.studio.models import Hall
from apps.subscriptions.services import deduct_visit, get_valid_subscription
from apps.users.models import User


def validate_session_conflicts(
    hall_id: int,
    trainer_id: int,
    start_time,
    end_time,
    capacity: int | None = None,
    exclude_session_id: int | None = None,
) -> None:
    """Проверяет отсутствие пересечений по залу и тренеру, а также лимит зала."""
    if end_time <= start_time:
        raise ValidationError("Время окончания занятия должно быть позже времени начала.")

    if capacity is not None:
        hall = Hall.objects.get(pk=hall_id)
        if capacity > hall.max_capacity:
            raise ValidationError(
                f"Лимит участников ({capacity}) превышает вместимость зала ({hall.max_capacity})."
            )

    overlapping = TrainingSession.objects.filter(
        status=TrainingSession.Status.SCHEDULED,
        start_time__lt=end_time,
        end_time__gt=start_time,
    )
    if exclude_session_id is not None:
        overlapping = overlapping.exclude(pk=exclude_session_id)

    if overlapping.filter(hall_id=hall_id).exists():
        raise ValidationError("Выбранный зал уже занят в указанный интервал времени.")

    if overlapping.filter(trainer_id=trainer_id).exists():
        raise ValidationError("У выбранного тренера уже назначено занятие на это время.")


@transaction.atomic
def book_session(client: User, session_id: int) -> tuple[str, Booking | WaitlistEntry]:
    """Атомарная онлайн-запись с пессимистической блокировкой и листом ожидания."""
    session = (
        TrainingSession.objects.select_for_update()
        .select_related("hall", "direction")
        .get(pk=session_id)
    )
    now = timezone.now()

    if session.status != TrainingSession.Status.SCHEDULED or session.start_time <= now:
        raise ValidationError("Запись на выбранное занятие недоступна.")

    if Booking.objects.filter(
        session=session,
        client=client,
        status=Booking.Status.BOOKED,
    ).exists():
        raise ValidationError("Вы уже записаны на это занятие.")

    subscription = get_valid_subscription(client, timezone.localdate(session.start_time))
    if subscription is None:
        raise ValidationError("Отсутствует активный абонемент с доступными занятиями.")

    active_count = Booking.objects.filter(
        session=session,
        status=Booking.Status.BOOKED,
    ).count()

    if active_count < session.capacity:
        booking = Booking.objects.create(
            session=session,
            client=client,
            subscription=subscription,
            status=Booking.Status.BOOKED,
        )
        return "booked", booking

    waitlist_entry, created = WaitlistEntry.objects.get_or_create(
        session=session,
        client=client,
    )
    if not created and not waitlist_entry.is_promoted:
        raise ValidationError("Вы уже находитесь в листе ожидания.")
    if not created and waitlist_entry.is_promoted:
        waitlist_entry.is_promoted = False
        waitlist_entry.save(update_fields=["is_promoted"])
    return "waitlisted", waitlist_entry


def promote_waitlist(session: TrainingSession) -> Booking | None:
    """Переводит первого подходящего кандидата из листа ожидания в основной состав (FIFO)."""
    if session.status != TrainingSession.Status.SCHEDULED or session.start_time <= timezone.now():
        return None

    active_count = Booking.objects.filter(
        session=session,
        status=Booking.Status.BOOKED,
    ).count()
    if active_count >= session.capacity:
        return None

    candidates = (
        WaitlistEntry.objects.select_for_update()
        .select_related("client")
        .filter(session=session, is_promoted=False)
        .order_by("created_at")
    )
    session_date = timezone.localdate(session.start_time)

    for entry in candidates:
        if Booking.objects.filter(
            session=session,
            client=entry.client,
            status=Booking.Status.BOOKED,
        ).exists():
            continue
        sub = get_valid_subscription(entry.client, session_date)
        if sub is None:
            continue
        booking = Booking.objects.create(
            session=session,
            client=entry.client,
            subscription=sub,
            status=Booking.Status.BOOKED,
        )
        entry.is_promoted = True
        entry.save(update_fields=["is_promoted"])
        return booking

    return None


@transaction.atomic
def cancel_booking(
    booking_id: int,
    performed_by: User,
    now=None,
) -> tuple[Booking, Booking | None]:
    """Отменяет бронирование с учётом порога бесплатной отмены и продвигает очередь."""
    booking = (
        Booking.objects.select_for_update()
        .select_related("session", "subscription", "client")
        .get(pk=booking_id)
    )
    session = TrainingSession.objects.select_for_update().get(pk=booking.session_id)

    if booking.client_id != performed_by.id and not performed_by.is_studio_admin:
        raise PermissionDenied("Недостаточно прав для отмены данного бронирования.")

    if booking.status != Booking.Status.BOOKED:
        raise ValidationError("Отменить можно только активное бронирование.")

    current_time = now or timezone.now()
    deadline = session.start_time - timedelta(hours=session.cancel_deadline_hours)

    if current_time <= deadline:
        booking.status = Booking.Status.CANCELED
    else:
        booking.status = Booking.Status.LATE_CANCEL
        if not booking.is_deducted and booking.subscription_id:
            deduct_visit(booking.subscription_id)
            booking.is_deducted = True

    booking.save(update_fields=["status", "is_deducted", "updated_at"])
    promoted = promote_waitlist(session)
    return booking, promoted


@transaction.atomic
def mark_attendance(
    session_id: int,
    attendance_map: dict[int, str],
    complete_session: bool = False,
) -> TrainingSession:
    """Фиксирует явку участников (attended / no_show) и однократно списывает занятия."""
    session = TrainingSession.objects.select_for_update().get(pk=session_id)
    allowed_statuses = {Booking.Status.ATTENDED, Booking.Status.NO_SHOW, Booking.Status.BOOKED}

    bookings = Booking.objects.select_for_update().filter(
        session=session,
        pk__in=attendance_map.keys(),
    )
    for booking in bookings:
        new_status = attendance_map.get(booking.pk)
        if new_status not in allowed_statuses:
            continue
        booking.status = new_status
        if new_status in (Booking.Status.ATTENDED, Booking.Status.NO_SHOW):
            if not booking.is_deducted and booking.subscription_id:
                deduct_visit(booking.subscription_id)
                booking.is_deducted = True
        booking.save(update_fields=["status", "is_deducted", "updated_at"])

    if complete_session and session.status == TrainingSession.Status.SCHEDULED:
        session.status = TrainingSession.Status.COMPLETED
        session.save(update_fields=["status"])

    return session
