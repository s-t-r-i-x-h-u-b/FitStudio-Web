from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.schedule.models import TrainingSession
from apps.studio.models import Direction, Hall
from apps.subscriptions.models import Payment, SubscriptionPlan
from apps.subscriptions.services import sell_subscription
from apps.users.models import ClientProfile, TrainerProfile, User


class Command(BaseCommand):
    help = "Заполняет БД демонстрационными данными (включая участников контрольного примера)."

    def handle(self, *args, **options):
        # 1. Пользователи (Управляющий, Администратор, Тренеры, Клиенты)
        manager, _ = User.objects.get_or_create(
            email="manager@fitstudio.local",
            defaults={
                "full_name": "Орлов Сергей Павлович",
                "phone": "+79001000001",
                "role": User.Role.MANAGER,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        manager.set_password("Manager123!")
        manager.save()

        admin_user, _ = User.objects.get_or_create(
            email="admin@fitstudio.local",
            defaults={
                "full_name": "Смирнова Елена Викторовна",
                "phone": "+79001000002",
                "role": User.Role.ADMIN,
                "is_staff": True,
            },
        )
        admin_user.set_password("Admin123!")
        admin_user.save()

        trainer, _ = User.objects.get_or_create(
            email="trainer@fitstudio.local",
            defaults={
                "full_name": "Козлова Анна Игоревна",
                "phone": "+79001000003",
                "role": User.Role.TRAINER,
            },
        )
        trainer.set_password("Trainer123!")
        trainer.save()
        tp, _ = TrainerProfile.objects.get_or_create(user=trainer)
        tp.specialization = "Пилатес Mat, Стретчинг, Здоровая спина"
        tp.bio = "Сертифицированный инструктор по пилатесу и функциональному тренингу, стаж 7 лет."
        tp.rate_per_session = Decimal("1500.00")
        tp.save()

        trainer_2, _ = User.objects.get_or_create(
            email="trainer2@fitstudio.local",
            defaults={
                "full_name": "Морозов Артём Дмитриевич",
                "phone": "+79001000004",
                "role": User.Role.TRAINER,
            },
        )
        trainer_2.set_password("Trainer123!")
        trainer_2.save()
        tp2, _ = TrainerProfile.objects.get_or_create(user=trainer_2)
        tp2.specialization = "Функциональный тренинг, Йога"
        tp2.bio = "Специалист по силовой выносливости и мобильности суставов, стаж 5 лет."
        tp2.rate_per_session = Decimal("1700.00")
        tp2.save()

        clients_data = [
            ("ivanova@example.ru", "Иванова Мария Сергеевна", "+79002000001", "Нет"),
            ("petrov@example.ru", "Петров Дмитрий Алексеевич", "+79002000002", "Щадящая нагрузка на колени"),
            ("sokolova@example.ru", "Соколова Ольга Николаевна", "+79002000003", "Нет"),
        ]
        clients = []
        for email, name, phone, notes in clients_data:
            c, _ = User.objects.get_or_create(
                email=email,
                defaults={"full_name": name, "phone": phone, "role": User.Role.CLIENT},
            )
            c.set_password("Client123!")
            c.save()
            cp, _ = ClientProfile.objects.get_or_create(user=c)
            cp.health_notes = notes
            cp.save()
            clients.append(c)

        # 2. Залы и направления
        hall_1, _ = Hall.objects.get_or_create(
            name="Зал №1 — Пилатес",
            defaults={"max_capacity": 2, "description": "Малый зал (настроен под контрольный пример на 2 места)."},
        )
        hall_2, _ = Hall.objects.get_or_create(
            name="Зал №2 — Групповой",
            defaults={"max_capacity": 10, "description": "Просторный зал для йоги, стретчинга и функциональных тренировок."},
        )

        dir_pilates, _ = Direction.objects.get_or_create(
            title="Пилатес Mat",
            defaults={
                "level": Direction.Level.BEGINNER,
                "duration_minutes": 60,
                "description": "Укрепление глубоких мышц кора, улучшение осанки и гибкости.",
            },
        )
        dir_stretch, _ = Direction.objects.get_or_create(
            title="Стретчинг",
            defaults={
                "level": Direction.Level.ALL,
                "duration_minutes": 55,
                "description": "Мягкая растяжка и снятие мышечного напряжения.",
            },
        )
        dir_func, _ = Direction.objects.get_or_create(
            title="Функциональный тренинг",
            defaults={
                "level": Direction.Level.INTERMEDIATE,
                "duration_minutes": 60,
                "description": "Интервальная силовая тренировка на всё тело.",
            },
        )

        # 3. Тарифы
        plan_single, _ = SubscriptionPlan.objects.get_or_create(
            name="Разовое посещение",
            defaults={
                "plan_type": SubscriptionPlan.PlanType.SINGLE,
                "visits_count": 1,
                "duration_days": 14,
                "price": Decimal("950.00"),
                "max_freeze_days": 0,
            },
        )
        plan_pack, _ = SubscriptionPlan.objects.get_or_create(
            name="Пакет 8 занятий",
            defaults={
                "plan_type": SubscriptionPlan.PlanType.PACK,
                "visits_count": 8,
                "duration_days": 30,
                "price": Decimal("6400.00"),
                "max_freeze_days": 7,
            },
        )
        SubscriptionPlan.objects.get_or_create(
            name="Безлимит 30 дней",
            defaults={
                "plan_type": SubscriptionPlan.PlanType.UNLIMITED,
                "visits_count": None,
                "duration_days": 30,
                "price": Decimal("9900.00"),
                "max_freeze_days": 10,
            },
        )

        # 4. Оформление абонементов клиентам (если ещё нет активных)
        for c in clients:
            if not c.subscriptions.exists():
                sell_subscription(c, plan_pack, Payment.Method.CARD)

        # 5. Предстоящие занятия
        base_dt = (timezone.now() + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
        sessions_spec = [
            (dir_pilates, trainer, hall_1, base_dt, 60, 2),
            (dir_stretch, trainer, hall_2, base_dt + timedelta(hours=1, minutes=30), 55, 10),
            (dir_func, trainer_2, hall_2, base_dt + timedelta(days=1), 60, 10),
            (dir_pilates, trainer, hall_1, base_dt + timedelta(days=2), 60, 2),
        ]
        for direction, tr, hall, start, dur, cap in sessions_spec:
            TrainingSession.objects.get_or_create(
                direction=direction,
                trainer=tr,
                hall=hall,
                start_time=start,
                defaults={
                    "end_time": start + timedelta(minutes=dur),
                    "capacity": cap,
                    "cancel_deadline_hours": 6,
                },
            )

        self.stdout.write(self.style.SUCCESS("Демонстрационные данные FitStudio успешно загружены!"))
