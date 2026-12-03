from datetime import date, timedelta

from django.http import HttpResponse
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from apps.analytics.services import (
    build_revenue_report,
    build_trainer_payroll,
    calculate_hall_occupancy,
    export_analytics_csv,
    export_analytics_xlsx,
    get_churn_risk_clients,
)
from apps.users.mixins import RoleRequiredMixin
from apps.users.models import User


def _parse_period(request) -> tuple[date, date]:
    today = timezone.localdate()
    default_from = today.replace(day=1)
    default_to = today + timedelta(days=30)
    raw_from = request.GET.get("from")
    raw_to = request.GET.get("to")
    try:
        date_from = date.fromisoformat(raw_from) if raw_from else default_from
    except ValueError:
        date_from = default_from
    try:
        date_to = date.fromisoformat(raw_to) if raw_to else default_to
    except ValueError:
        date_to = default_to
    if date_to < date_from:
        date_to = date_from
    return date_from, date_to


class AnalyticsDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.MANAGER,)
    template_name = "analytics/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        date_from, date_to = _parse_period(self.request)
        ctx["date_from"] = date_from
        ctx["date_to"] = date_to
        ctx["revenue"] = build_revenue_report(date_from, date_to)
        ctx["occupancy"] = calculate_hall_occupancy(date_from, date_to)
        ctx["payroll"] = build_trainer_payroll(date_from, date_to)
        ctx["churn_clients"] = get_churn_risk_clients(inactive_days=14)
        return ctx


class ReportExportXlsxView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.MANAGER,)

    def get(self, request):
        date_from, date_to = _parse_period(request)
        fmt = request.GET.get("format", "xlsx").lower()
        if fmt == "csv":
            data = export_analytics_csv(date_from, date_to)
            resp = HttpResponse(data, content_type="text/csv; charset=utf-8-sig")
            resp["Content-Disposition"] = (
                f'attachment; filename="analytics_{date_from:%Y-%m}.csv"'
            )
            return resp

        data = export_analytics_xlsx(date_from, date_to)
        resp = HttpResponse(
            data,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = (
            f'attachment; filename="analytics_{date_from:%Y-%m}.xlsx"'
        )
        return resp
