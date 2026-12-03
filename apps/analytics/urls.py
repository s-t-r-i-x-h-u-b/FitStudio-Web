from django.urls import path
from apps.analytics.views import AnalyticsDashboardView, ReportExportXlsxView

app_name = "analytics"

urlpatterns = [
    path("", AnalyticsDashboardView.as_view(), name="dashboard"),
    path("export/", ReportExportXlsxView.as_view(), name="export"),
]
