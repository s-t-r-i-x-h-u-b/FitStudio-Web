from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Необходимо указать адрес электронной почты.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.MANAGER)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Суперпользователь должен иметь is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Суперпользователь должен иметь is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        CLIENT = "client", "Клиент"
        TRAINER = "trainer", "Тренер"
        ADMIN = "admin", "Администратор"
        MANAGER = "manager", "Управляющий"

    username = None
    email = models.EmailField("Электронная почта", unique=True)
    phone = models.CharField("Телефон", max_length=20, unique=True)
    full_name = models.CharField("ФИО", max_length=150)
    role = models.CharField(
        "Роль",
        max_length=20,
        choices=Role.choices,
        default=Role.CLIENT,
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name", "phone"]

    objects = UserManager()

    class Meta:
        db_table = "users_user"
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering = ["full_name"]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.get_role_display()})"

    @property
    def is_client(self) -> bool:
        return self.role == self.Role.CLIENT

    @property
    def is_trainer(self) -> bool:
        return self.role == self.Role.TRAINER

    @property
    def is_studio_admin(self) -> bool:
        return self.role in (self.Role.ADMIN, self.Role.MANAGER) or self.is_superuser

    @property
    def is_manager(self) -> bool:
        return self.role == self.Role.MANAGER or self.is_superuser


class ClientProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="client_profile",
        verbose_name="Пользователь",
    )
    birth_date = models.DateField("Дата рождения", null=True, blank=True)
    health_notes = models.TextField("Ограничения по здоровью", blank=True, default="")
    created_at = models.DateTimeField("Дата регистрации", auto_now_add=True)

    class Meta:
        db_table = "users_clientprofile"
        verbose_name = "Профиль клиента"
        verbose_name_plural = "Профили клиентов"

    def __str__(self) -> str:
        return f"Клиент: {self.user.full_name}"


class TrainerProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="trainer_profile",
        verbose_name="Пользователь",
    )
    specialization = models.CharField("Специализация", max_length=200, blank=True, default="")
    bio = models.TextField("О тренере", blank=True, default="")
    photo = models.ImageField("Фотография", upload_to="trainers/", null=True, blank=True)
    rate_per_session = models.DecimalField(
        "Ставка за занятие (руб.)",
        max_digits=10,
        decimal_places=2,
        default=0,
    )

    class Meta:
        db_table = "users_trainerprofile"
        verbose_name = "Профиль тренера"
        verbose_name_plural = "Профили тренеров"
        constraints = [
            models.CheckConstraint(
                condition=Q(rate_per_session__gte=0),
                name="trainer_non_negative_rate",
            )
        ]

    def __str__(self) -> str:
        return f"Тренер: {self.user.full_name}"
