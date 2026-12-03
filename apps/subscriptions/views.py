from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import DetailView, FormView, ListView

from apps.subscriptions.forms import FreezeSubscriptionForm, SellSubscriptionForm
from apps.subscriptions.models import ClientSubscription
from apps.subscriptions.services import freeze_subscription, sell_subscription
from apps.users.mixins import RoleRequiredMixin
from apps.users.models import User


class ClientManageView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)
    template_name = "admin_panel/clients.html"
    context_object_name = "clients"
    paginate_by = 25

    def get_queryset(self):
        qs = (
            User.objects.filter(role=User.Role.CLIENT)
            .select_related("client_profile")
            .prefetch_related("subscriptions__plan")
        )
        query = self.request.GET.get("q", "").strip()
        if query:
            qs = qs.filter(
                Q(full_name__icontains=query)
                | Q(phone__icontains=query)
                | Q(email__icontains=query)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["query"] = self.request.GET.get("q", "").strip()
        return ctx


class ClientDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)
    model = User
    template_name = "admin_panel/client_detail.html"
    context_object_name = "client_user"

    def get_queryset(self):
        return User.objects.filter(role=User.Role.CLIENT).select_related("client_profile")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        client = self.object
        ctx["subscriptions"] = client.subscriptions.select_related("plan").prefetch_related("freezes")
        ctx["payments"] = client.payments.select_related("subscription__plan")
        ctx["bookings"] = client.bookings.select_related(
            "session__direction", "session__trainer", "session__hall"
        ).order_by("-session__start_time")[:30]
        return ctx


class SellSubscriptionView(RoleRequiredMixin, FormView):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)
    form_class = SellSubscriptionForm
    template_name = "admin_panel/sell_subscription.html"

    def dispatch(self, request, *args, **kwargs):
        self.client_user = get_object_or_404(User, pk=kwargs["client_id"], role=User.Role.CLIENT)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["client_user"] = self.client_user
        return ctx

    def form_valid(self, form):
        try:
            sub, payment = sell_subscription(
                client=self.client_user,
                plan=form.cleaned_data["plan"],
                start_date=form.cleaned_data["start_date"],
                payment_method=form.cleaned_data["payment_method"],
            )
            messages.success(
                self.request,
                f"Абонемент «{sub.plan.name}» оформлен (оплата {payment.amount} руб.).",
            )
        except ValidationError as exc:
            messages.error(self.request, "; ".join(exc.messages))
            return self.form_invalid(form)
        return redirect("subscriptions:client_detail", pk=self.client_user.pk)


class FreezeSubscriptionView(RoleRequiredMixin, FormView):
    allowed_roles = (User.Role.ADMIN, User.Role.MANAGER)
    form_class = FreezeSubscriptionForm
    template_name = "admin_panel/freeze_subscription.html"

    def dispatch(self, request, *args, **kwargs):
        self.subscription = get_object_or_404(
            ClientSubscription.objects.select_related("client", "plan"),
            pk=kwargs["subscription_id"],
        )
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["subscription"] = self.subscription
        return ctx

    def form_valid(self, form):
        try:
            freeze_subscription(
                subscription_id=self.subscription.pk,
                freeze_start=form.cleaned_data["start_date"],
                freeze_end=form.cleaned_data["end_date"],
                performed_by=self.request.user,
            )
            messages.success(self.request, "Абонемент заморожен, срок действия продлён.")
        except ValidationError as exc:
            messages.error(self.request, "; ".join(exc.messages))
            return self.form_invalid(form)
        return redirect("subscriptions:client_detail", pk=self.subscription.client_id)
