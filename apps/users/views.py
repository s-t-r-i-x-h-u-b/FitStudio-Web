from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, UpdateView

from apps.users.forms import ClientRegistrationForm, ProfileUpdateForm, UserLoginForm
from apps.users.models import User


class RegisterView(CreateView):
    form_class = ClientRegistrationForm
    template_name = "users/register.html"
    success_url = reverse_lazy("schedule:cabinet")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        messages.success(self.request, "Регистрация успешно завершена! Добро пожаловать в FitStudio.")
        return response


class UserLoginView(LoginView):
    authentication_form = UserLoginForm
    template_name = "users/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        next_url = self.get_redirect_url()
        if next_url:
            return next_url
        user = self.request.user
        if user.role == User.Role.MANAGER:
            return reverse("analytics:dashboard")
        if user.role == User.Role.ADMIN:
            return reverse("subscriptions:clients")
        if user.role == User.Role.TRAINER:
            return reverse("schedule:trainer_sessions")
        return reverse("schedule:cabinet")


class UserLogoutView(LogoutView):
    next_page = reverse_lazy("studio:home")


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    form_class = ProfileUpdateForm
    template_name = "users/profile.html"
    success_url = reverse_lazy("users:profile")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Данные профиля обновлены.")
        return super().form_valid(form)
