import csv
import io
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, Max, Q, Sum
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from apps.schedule.models import Booking, TrainingSession
from apps.subscriptions.models import ClientSubscription, Payment
from apps.users.models import User


def _period_bounds(date_from: date, date_to: date):
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(date_from, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(date_to, time.max), tz)
    return start_dt, end_dt


def build_revenue_report(date_from: date, date_to: date) -> dict:
    start_dt, end_dt = _period_bounds(date_from, date_to)
    payments = Payment.objects.filter(paid_at__range=(start_dt, end_dt))

    total = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    by_plan = list(
        payments.values("subscription__plan__name")
        .annotate(total_amount=Sum("amount"), sales_count=Count("id"))
        .order_by("-total_amount")
    )
    by_method = list(
        payments.values("payment_method")
        .annotate(total_amount=Sum("amount"), sales_count=Count("id"))
        .order_by("-total_amount")
    )
    method_labels = dict(Payment.Method.choices)
    for row in by_method:
        row["method_label"] = method_labels.get(row["payment_method"], row["payment_method"])

    return {"total_revenue": total, "by_plan": by_plan, "by_method": by_method}


def calculate_hall_occupancy(date_from: date, date_to: date) -> dict:
    start_dt, end_dt = _period_bounds(date_from, date_to)
    sessions = (
        TrainingSession.objects.filter(
            status=TrainingSession.Status.COMPLETED,
            start_time__range=(start_dt, end_dt),
        )
        .select_related("hall", "direction")
        .annotate(
            fact_count=Count(
                "bookings",
                filter=Q(bookings__status__in=[Booking.Status.ATTENDED, Booking.Status.NO_SHOW]),
                distinct=True,
            )
        )
    )

    total_fact = 0
    total_capacity = 0
    by_hall_map: dict[str, dict] = {}
    by_direction_map: dict[str, dict] = {}

    for s in sessions:
        total_fact += s.fact_count
        total_capacity += s.capacity

        h_entry = by_hall_map.setdefault(
            s.hall.name, {"hall_name": s.hall.name, "sessions": 0, "fact": 0, "capacity": 0}
        )
        h_entry["sessions"] += 1
        h_entry["fact"] += s.fact_count
        h_entry["capacity"] += s.capacity

        d_entry = by_direction_map.setdefault(
            s.direction.title, {"direction": s.direction.title, "sessions": 0, "fact": 0, "capacity": 0}
        )
        d_entry["sessions"] += 1
        d_entry["fact"] += s.fact_count
        d_entry["capacity"] += s.capacity

    for row in by_hall_map.values():
        row["load_pct"] = round((row["fact"] / row["capacity"]) * 100, 1) if row["capacity"] else 0.0
    for row in by_direction_map.values():
        row["load_pct"] = round((row["fact"] / row["capacity"]) * 100, 1) if row["capacity"] else 0.0

    overall_pct = round((total_fact / total_capacity) * 100, 1) if total_capacity else 0.0
    return {
        "completed_sessions": len(sessions),
        "total_fact": total_fact,
        "total_capacity": total_capacity,
        "overall_load_pct": overall_pct,
        "by_hall": sorted(by_hall_map.values(), key=lambda x: x["load_pct"], reverse=True),
        "by_direction": sorted(by_direction_map.values(), key=lambda x: x["fact"], reverse=True),
    }


def build_trainer_payroll(date_from: date, date_to: date) -> list[dict]:
    start_dt, end_dt = _period_bounds(date_from, date_to)
    grouped = (
        TrainingSession.objects.filter(
            status=TrainingSession.Status.COMPLETED,
            start_time__range=(start_dt, end_dt),
        )
        .values("trainer_id", "trainer__full_name", "trainer__trainer_profile__rate_per_session")
        .annotate(sessions_count=Count("id"))
        .order_by("trainer__full_name")
    )
    rows = []
    for item in grouped:
        rate = item["trainer__trainer_profile__rate_per_session"] or Decimal("0.00")
        count = item["sessions_count"]
        rows.append(
            {
                "trainer_name": item["trainer__full_name"],
                "sessions_count": count,
                "rate": rate,
                "total_pay": rate * count,
            }
        )
    return rows


def get_churn_risk_clients(inactive_days: int = 14) -> list[dict]:
    """Клиенты с активным абонементом, не посещавшие студию более N дней."""
    cutoff = timezone.now() - timedelta(days=inactive_days)
    today = timezone.localdate()

    active_clients = (
        User.objects.filter(
            role=User.Role.CLIENT,
            subscriptions__status=ClientSubscription.Status.ACTIVE,
            subscriptions__end_date__gte=today,
        )
        .distinct()
        .annotate(
            last_visit=Max(
                "bookings__session__start_time",
                filter=Q(bookings__status=Booking.Status.ATTENDED),
            )
        )
        .filter(Q(last_visit__isnull=True) | Q(last_visit__lt=cutoff))
        .order_by("full_name")
    )
    return [
        {
            "id": u.pk,
            "full_name": u.full_name,
            "phone": u.phone,
            "email": u.email,
            "last_visit": u.last_visit,
        }
        for u in active_clients
    ]


def export_analytics_xlsx(date_from: date, date_to: date) -> bytes:
    """Формирует Excel-книгу с 3 листами в памяти."""
    revenue = build_revenue_report(date_from, date_to)
    occupancy = calculate_hall_occupancy(date_from, date_to)
    payroll = build_trainer_payroll(date_from, date_to)

    wb = Workbook()
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def style_header(ws):
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")

    # Лист 1: Выручка
    ws1 = wb.active
    ws1.title = "Выручка"
    ws1.append(["Тариф", "Количество продаж", "Сумма (руб.)"])
    style_header(ws1)
    for row in revenue["by_plan"]:
        ws1.append([row["subscription__plan__name"], row["sales_count"], float(row["total_amount"])])
    ws1.append(["ИТОГО", "", float(revenue["total_revenue"])])

    # Лист 2: Загрузка залов
    ws2 = wb.create_sheet("Загрузка залов")
    ws2.append(["Зал", "Проведено занятий", "Факт посещений", "Суммарная вместимость", "Загрузка (%)"])
    style_header(ws2)
    for row in occupancy["by_hall"]:
        ws2.append([row["hall_name"], row["sessions"], row["fact"], row["capacity"], row["load_pct"]])

    # Лист 3: Ведомость тренеров
    ws3 = wb.create_sheet("Ведомость тренеров")
    ws3.append(["Тренер", "Проведено занятий", "Ставка (руб.)", "К начислению (руб.)"])
    style_header(ws3)
    for row in payroll:
        ws3.append([row["trainer_name"], row["sessions_count"], float(row["rate"]), float(row["total_pay"])])

    for ws in (ws1, ws2, ws3):
        for col in ws.columns:
            max_len = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_analytics_csv(date_from: date, date_to: date) -> bytes:
    """Формирует CSV-выгрузку ведомости тренеров и выручки в UTF-8 BOM."""
    revenue = build_revenue_report(date_from, date_to)
    payroll = build_trainer_payroll(date_from, date_to)

    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(["Раздел", "Показатель", "Количество", "Сумма (руб.)"])
    for r in revenue["by_plan"]:
        writer.writerow(["Выручка", r["subscription__plan__name"], r["sales_count"], r["total_amount"]])
    writer.writerow(["Выручка", "ИТОГО", "", revenue["total_revenue"]])
    for p in payroll:
        writer.writerow(["Ведомость тренеров", p["trainer_name"], p["sessions_count"], p["total_pay"]])
    return out.getvalue().encode("utf-8-sig")
