"""Корневая маршрутизация URL проекта FitStudio Web."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.shortcuts import render
from django.urls import include, path


def custom_permission_denied(request, exception=None):
    return render(request, "errors/403.html", status=403)


def custom_page_not_found(request, exception=None):
    return render(request, "errors/404.html", status=404)


handler403 = custom_permission_denied
handler404 = custom_page_not_found

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.studio.urls")),
    path("users/", include("apps.users.urls")),
    path("schedule/", include("apps.schedule.urls")),
    path("admin-panel/", include("apps.subscriptions.urls")),
    path("analytics/", include("apps.analytics.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
