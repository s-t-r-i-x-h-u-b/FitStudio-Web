from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


class RoleRequiredMixin(LoginRequiredMixin):
    """Ограничивает доступ к представлению на основе поля User.role."""

    allowed_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if (
            self.allowed_roles
            and request.user.role not in self.allowed_roles
            and not request.user.is_superuser
        ):
            raise PermissionDenied("Доступ запрещён: недостаточно прав для просмотра раздела.")
        return super().dispatch(request, *args, **kwargs)
