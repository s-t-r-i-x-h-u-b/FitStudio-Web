from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, ListView, TemplateView, UpdateView

from apps.schedule.filters import SessionFilter
from apps.schedule.forms import TrainingSessionForm
from apps.schedule.models import Booking, TrainingSession, WaitlistEntry
from apps.schedule.services import book_session, cancel_booking, mark_attendance
from apps.users.mixins import RoleRequiredMixin
from apps.users.models import User


class ScheduleListView(ListView):
    model = TrainingSession
    template_name = "schedule/schedule_list.html"
    context_object_name = "sessions"

    def get_queryset(self):
        base_qs = (
            TrainingSession.objects.filter(
                status=TrainingSession.Status.SCHEDULED,
                start_time__gte=timezone.now(),
            )
            .select_related("direction", "trainer", "hall")
            .annotate(
                booked_count=Count(
                    "bookings",
                    filter=Q(bookings__status=Booking.Status.BOOKED),
                    distinct=True,
                ),
                waitlist_count=Count(
                    "waitlist_entries",
                    filter=Q(waitlist_entries__is_promoted=False),
                    distinct=True,
                ),
            )
            .order_by("start_time")
        )
        self.filterset = SessionFilter(self.request.GET, queryset=base_qs)
        return self.filterset.qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter"] = self.filterset
        user_booked_ids: set[int] = set()
        user_waitlist_ids: set[int] = set()
        if self.request.user.is_authenticated:
            user_booked_ids = set(
                Booking.objects.filter(
                    client=self.request.user,
                    status=Booking.Status.BOOKED,
                ).values_list("session_id", flat=True)
            )
            user_waitlist_ids = set(
                WaitlistEntry.objects.filter(
                    client=self.request.user,
                    is_promoted=False,
                ).values_list("session_id", flat=True)
            )
        ctx["user_booked_ids"] = user_booked_ids
        ctx["user_waitlist_ids"] = user_waitlist_ids
        return ctx

    def render_to_response(self, context, **response_kwargs):
        if self.request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return render(self.request, "schedule/_session_grid.html", context)
        return super().render_to_response(context, **response_kwargs)


class BookSessionView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.CLIENT,)

    def post(self, request, session_id: int):
        try:
            result, obj = book_session(request.user, session_id)
            if result == "booked":
                messages.success(request, "Вы успешно записаны на занятие.")
            else:
                position = WaitlistEntry.objects.filter(
                    session_id=session_id,
                    is_promoted=False,
                    created_at__lte=obj.created_at,
                ).count()
                messages.info(
                    request,
                    f"Свободных мест нет. Вы добавлены в лист ожидания (позиция {position}).",
                )
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        return redirect(request.META.get("HTTP_REFERER") or "schedule:list")


class CancelBookingView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.CLIENT, User.Role.ADMIN, User.Role.MANAGER)

    def post(self, request, booking_id: int):
        try:
            booking, promoted = cancel_booking(booking_id, performed_by=request.user)
            if booking.status == Booking.Status.CANCELED:
                messages.success(request, "Запись отменена без списания занятия.")
            else:
                messages.warning(
                    request,
                    "Выполнена поздняя отмена. С абонемента списано 1 занятие.",
                )
            if promoted and request.user.is_studio_admin:
                messages.info(
                    request,
                    f"Из листа ожидания автоматически записан клиент: {promoted.client.full_name}.",
                )
        except (ValidationError, PermissionDenied) as exc:
            msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
        return redirect(request.META.get("HTTP_REFERER") or "schedule:cabinet")


class ClientCabinetView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.CLIENT,)
    template_name = "cabinet/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx["active_subscriptions"] = user.subscriptions.filter(
            status__in=["active", "frozen"]
        ).select_related("plan")
        ctx["all_subscriptions"] = user.subscriptions.select_related("plan")[:10]
        ctx["upcoming_bookings"] = (
            Booking.objects.filter(
                client=user,
                status=Booking.Status.BOOKED,
                session__start_time__gte=timezone.now(),
            )
            .select_related("session__direction", "session__trainer", "session__hall")
            .order_by("session__start_time")
        )
        ctx["waitlist_entries"] = (
            WaitlistEntry.objects.filter(
                client=user,
                is_promoted=False,
                session__start_time__gte=timezone.now(),
            )
            .select_related("session__direction", "session__trainer", "session__hall")
            .order_by("session__start_time")
        )
        ctx["history_bookings"] = (
            Booking.objects.filter(client=user)
            .exclude(status=Booking.Status.BOOKED, session__start_time__gte=timezone.now())
            .select_related("session__direction", "session__trainer", "session__hall")
            .order_by("-session__start_time")[:25]
        )
        return ctx


class TrainerScheduleView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.TRAINER, User.Role.ADMIN, User.Role.MANAGER)
    template_name = "trainer/sessions.html"
    context_object_name = "sessions"

    def get_queryset(self):
        qs = (
            TrainingSession.objects.select_related("direction", "hall", "trainer")
            .annotate(
                booked_count=Count(
                    "bookings",
                    filter=Q(bookings__status__in=[
                        Booking.Status.BOOKED,
                        Booking.Status.ATTENDED,
                        Booking.Status.NO_SHOW,
                    ]),
                    distinct=True,
                )
            )
            .order_by("-start_time")
        )
        if self.request.user.role == User.Role.TRAINER:
            qs = qs.filter(trainer=self.request.user)
        return qs[:50]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        completed_qs = TrainingSession.objects.filter(status=TrainingSession.Status.COMPLETED)
        if self.request.user.role == User.Role.TRAINER:
            completed_qs = completed_qs.filter(trainer=self.request.user)
        ctx["completed_count"] = completed_qs.count()
        return ctx


class AttendanceMarkView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.TRAINER, User.Role.ADMIN, User.Role.MANAGER)
    template_name = "trainer/attendance_form.html"

    def _get_session(self, request, session_id: int) -> TrainingSession:
        session = get_object_or_404(
            TrainingSession.objects.select_related("direction", "hall", "trainer"),
            pk=session_id,
        )
        if request.user.role == User.Role.TRAINER and session.trainer_id != request.user.id:
            raise PermissionDenied("Тренер может отмечать посещаемость только на своих занятиях.")
        return session

    def get(self, request, session_id: int):
        session = self._get_session(request, session_id)
        bookings = (
            Booking.objects.filter(
                session=session,
                status__in=[
                    Booking.Status.BOOKED,
                    Booking.Status.ATTENDED,
                    Booking.Status.NO_SHOW,
                ],
            )
            .select_related("client__client_profile", "subscription__plan")
            .order_by("client__full_name")
        )
        return render(
            request,
            self.template_name,
            {"session": session, "bookings": bookings},
        )

    def post(self, request, session_id: int):
        session = self._get_session(request, session_id)
        attendance_map: dict[int, str] = {}
        for key, value in request.POST.items():
            if key.startswith("status_"):
                try:
                    booking_id = int(key.split("_", 1)[1])
                    attendance_map[booking_id] = value
                except ValueError:
                    continue
        complete_session = request.POST.get("complete_session") == "1"
        try:
            mark_attendance(
                session_id=session.pk,
                attendance_map=attendance_map,
                complete_session=complete_session,
            )
            messages.success(request, "Журнал посещаемости сохранён.")
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        return redirect("schedule:attendance", session_id=session.pk)


class SessionCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)
    model = TrainingSession
    form_class = TrainingSessionForm
    template_name = "schedule/session_form.html"
    success_url = reverse_lazy("schedule:list")

    def form_valid(self, form):
        messages.success(self.request, "Занятие добавлено в расписание.")
        return super().form_valid(form)


class SessionUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)
    model = TrainingSession
    form_class = TrainingSessionForm
    template_name = "schedule/session_form.html"
    success_url = reverse_lazy("schedule:list")

    def form_valid(self, form):
        messages.success(self.request, "Параметры занятия обновлены.")
        return super().form_valid(form)
