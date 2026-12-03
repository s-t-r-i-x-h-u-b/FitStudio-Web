from django.urls import path
from apps.studio.views import (
    HomeView,
    StudioManageView,
    TrialRequestCreateView,
    TrialRequestStatusUpdateView,
)

app_name = "studio"

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("trial-request/", TrialRequestCreateView.as_view(), name="trial_request"),
    path("studio/manage/", StudioManageView.as_view(), name="manage"),
    path(
        "studio/trial-request/<int:pk>/status/",
        TrialRequestStatusUpdateView.as_view(),
        name="trial_status",
    ),
]
