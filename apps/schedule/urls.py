from django.urls import path
from apps.schedule.views import (
    AttendanceMarkView,
    BookSessionView,
    CancelBookingView,
    ClientCabinetView,
    ScheduleListView,
    SessionCreateView,
    SessionUpdateView,
    TrainerScheduleView,
)

app_name = "schedule"

urlpatterns = [
    path("", ScheduleListView.as_view(), name="list"),
    path("book/<int:session_id>/", BookSessionView.as_view(), name="book"),
    path("cancel/<int:booking_id>/", CancelBookingView.as_view(), name="cancel"),
    path("cabinet/", ClientCabinetView.as_view(), name="cabinet"),
    path("trainer/sessions/", TrainerScheduleView.as_view(), name="trainer_sessions"),
    path("trainer/attendance/<int:session_id>/", AttendanceMarkView.as_view(), name="attendance"),
    path("manage/create/", SessionCreateView.as_view(), name="create"),
    path("manage/<int:pk>/edit/", SessionUpdateView.as_view(), name="edit"),
]
