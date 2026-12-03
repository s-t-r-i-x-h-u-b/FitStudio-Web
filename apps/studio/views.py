from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView

from apps.schedule.models import TrainingSession
from apps.studio.forms import DirectionForm, HallForm, TrialRequestForm
from apps.studio.models import Direction, Hall, TrialRequest
from apps.subscriptions.models import SubscriptionPlan
from apps.users.mixins import RoleRequiredMixin
from apps.users.models import User


class HomeView(TemplateView):
    template_name = "studio/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["directions"] = Direction.objects.all()
        ctx["halls"] = Hall.objects.filter(is_active=True)
        ctx["trainers"] = (
            User.objects.filter(role=User.Role.TRAINER, is_active=True)
            .select_related("trainer_profile")
        )
        ctx["plans"] = SubscriptionPlan.objects.filter(is_active=True).order_by("price")
        ctx["upcoming_sessions"] = (
            TrainingSession.objects.filter(
                status=TrainingSession.Status.SCHEDULED,
                start_time__gte=timezone.now(),
            )
            .select_related("direction", "trainer", "hall")[:6]
        )
        ctx["trial_form"] = TrialRequestForm()
        return ctx


class TrialRequestCreateView(CreateView):
    model = TrialRequest
    form_class = TrialRequestForm
    success_url = reverse_lazy("studio:home")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Заявка на пробное занятие отправлена! Администратор свяжется с вами в ближайшее время.",
        )
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Проверьте корректность заполнения заявки на пробное занятие.")
        return redirect("studio:home")


class StudioManageView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)
    template_name = "studio/manage.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["halls"] = Hall.objects.all()
        ctx["directions"] = Direction.objects.all()
        ctx["trial_requests"] = TrialRequest.objects.select_related("direction")[:30]
        ctx["hall_form"] = HallForm()
        ctx["direction_form"] = DirectionForm()
        return ctx

    def post(self, request, *args, **kwargs):
        action = request.POST.get("action")
        if action == "add_hall":
            form = HallForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, "Зал добавлен в справочник.")
            else:
                messages.error(request, "Ошибка добавления зала.")
        elif action == "add_direction":
            form = DirectionForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, "Направление добавлено в справочник.")
            else:
                messages.error(request, "Ошибка добавления направления.")
        return redirect("studio:manage")


class TrialRequestStatusUpdateView(RoleRequiredMixin, View):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)

    def post(self, request, pk: int):
        req = get_object_or_404(TrialRequest, pk=pk)
        new_status = request.POST.get("status")
        if new_status in dict(TrialRequest.Status.choices):
            req.status = new_status
            req.save(update_fields=["status"])
            messages.success(request, f"Статус заявки «{req.client_name}» обновлён.")
        return redirect("studio:manage")
