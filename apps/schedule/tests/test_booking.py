from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from apps.schedule.models import Booking, TrainingSession, WaitlistEntry
from apps.schedule.services import (
    book_session,
    cancel_booking,
    mark_attendance,
    validate_session_conflicts,
)
from apps.studio.models import Direction, Hall
from apps.subscriptions.models import Payment, SubscriptionPlan
from apps.subscriptions.services import sell_subscription
from apps.users.models import TrainerProfile, User


@pytest.fixture
def studio_setup(db):
    hall = Hall.objects.create(name="Зал Пилатес", max_capacity=2)
    direction = Direction.objects.create(title="Пилатес Mat", level="Базовый", duration_minutes=60)
    trainer = User.objects.create_user(
        email="tr@test.ru", password="Password123!", full_name="Тренер Анна", phone="+79000000001",
        role=User.Role.TRAINER,
    )
    TrainerProfile.objects.update_or_create(
        user=trainer, defaults={"rate_per_session": Decimal("1500.00")}
    )
    plan = SubscriptionPlan.objects.create(
        name="Пакет 8", plan_type=SubscriptionPlan.PlanType.PACK,
        visits_count=8, duration_days=30, price=Decimal("6400.00"), max_freeze_days=7,
    )
    return hall, direction, trainer, plan


def _make_client_with_sub(idx: int, plan: SubscriptionPlan):
    client = User.objects.create_user(
        email=f"c{idx}@test.ru",
        password="Password123!",
        full_name=f"Клиент {idx}",
        phone=f"+7900000100{idx}",
        role=User.Role.CLIENT,
    )
    sub, _ = sell_subscription(client, plan, Payment.Method.CARD)
    return client, sub


@pytest.mark.django_db
def test_overbooking_waitlist_and_timely_cancel_promotion(studio_setup):
    hall, direction, trainer, plan = studio_setup
    session = TrainingSession.objects.create(
        direction=direction,
        trainer=trainer,
        hall=hall,
        start_time=timezone.now() + timedelta(hours=24),
        end_time=timezone.now() + timedelta(hours=25),
        capacity=1,
        cancel_deadline_hours=6,
    )
    c1, sub1 = _make_client_with_sub(1, plan)
    c2, _ = _make_client_with_sub(2, plan)

    res1, booking1 = book_session(c1, session.pk)
    res2, wl_entry = book_session(c2, session.pk)

    assert res1 == "booked"
    assert res2 == "waitlisted"
    assert Booking.objects.filter(session=session, status=Booking.Status.BOOKED).count() == 1

    # Своевременная отмена (за 24 часа до начала, порог 6 часов)
    cancel_booking(booking1.pk, performed_by=c1)
    booking1.refresh_from_db()
    wl_entry.refresh_from_db()
    sub1.refresh_from_db()

    assert booking1.status == Booking.Status.CANCELED
    assert booking1.is_deducted is False
    assert sub1.remaining_visits == 8
    assert wl_entry.is_promoted is True
    assert Booking.objects.filter(session=session, client=c2, status=Booking.Status.BOOKED).exists()


@pytest.mark.django_db
def test_late_cancel_deducts_visit(studio_setup):
    hall, direction, trainer, plan = studio_setup
    session = TrainingSession.objects.create(
        direction=direction,
        trainer=trainer,
        hall=hall,
        start_time=timezone.now() + timedelta(hours=2),
        end_time=timezone.now() + timedelta(hours=3),
        capacity=2,
        cancel_deadline_hours=6,
    )
    c1, sub1 = _make_client_with_sub(3, plan)
    _, booking = book_session(c1, session.pk)

    cancel_booking(booking.pk, performed_by=c1)
    booking.refresh_from_db()
    sub1.refresh_from_db()

    assert booking.status == Booking.Status.LATE_CANCEL
    assert booking.is_deducted is True
    assert sub1.remaining_visits == 7


@pytest.mark.django_db
def test_schedule_conflict_detection(studio_setup):
    hall, direction, trainer, _ = studio_setup
    start = timezone.now() + timedelta(days=2)
    TrainingSession.objects.create(
        direction=direction,
        trainer=trainer,
        hall=hall,
        start_time=start,
        end_time=start + timedelta(hours=1),
        capacity=2,
    )
    with pytest.raises(ValidationError):
        validate_session_conflicts(
            hall_id=hall.pk,
            trainer_id=trainer.pk,
            start_time=start + timedelta(minutes=30),
            end_time=start + timedelta(hours=1, minutes=30),
            capacity=2,
        )


@pytest.mark.django_db
def test_mark_attendance_deducts_only_once(studio_setup):
    hall, direction, trainer, plan = studio_setup
    session = TrainingSession.objects.create(
        direction=direction,
        trainer=trainer,
        hall=hall,
        start_time=timezone.now() + timedelta(hours=12),
        end_time=timezone.now() + timedelta(hours=13),
        capacity=2,
    )
    c1, sub1 = _make_client_with_sub(4, plan)
    _, booking = book_session(c1, session.pk)

    mark_attendance(session.pk, {booking.pk: Booking.Status.ATTENDED}, complete_session=True)
    mark_attendance(session.pk, {booking.pk: Booking.Status.ATTENDED}, complete_session=True)

    sub1.refresh_from_db()
    assert sub1.remaining_visits == 7


@pytest.mark.django_db
def test_rbac_blocks_client_from_analytics(client, studio_setup):
    _, _, _, plan = studio_setup
    user, _ = _make_client_with_sub(5, plan)
    client.force_login(user)
    response = client.get(reverse("analytics:dashboard"))
    assert response.status_code == 403


@pytest.mark.django_db
def test_manager_can_export_xlsx(client, studio_setup):
    manager = User.objects.create_user(
        email="mgr@test.ru", password="Password123!", full_name="Директор", phone="+79009999999",
        role=User.Role.MANAGER,
    )
    client.force_login(manager)
    response = client.get(reverse("analytics:export"))
    assert response.status_code == 200
    assert "spreadsheetml" in response["Content-Type"]
