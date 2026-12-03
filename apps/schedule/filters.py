from datetime import date

import django_filters
from django import forms
from django.utils import timezone

from apps.schedule.models import TrainingSession
from apps.studio.models import Direction, Hall
from apps.users.models import User


class SessionFilter(django_filters.FilterSet):
    date = django_filters.DateFilter(
        field_name="start_time",
        lookup_expr="date",
        label="Дата",
        widget=forms.DateInput(
            attrs={"type": "date", "class": "form-control"},
            format="%Y-%m-%d",
        ),
    )
    direction = django_filters.ModelChoiceFilter(
        queryset=Direction.objects.all(),
        label="Направление",
        empty_label="Все направления",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    trainer = django_filters.ModelChoiceFilter(
        queryset=User.objects.filter(role=User.Role.TRAINER, is_active=True),
        label="Тренер",
        empty_label="Все тренеры",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    hall = django_filters.ModelChoiceFilter(
        queryset=Hall.objects.filter(is_active=True),
        label="Зал",
        empty_label="Все залы",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = TrainingSession
        fields = ["date", "direction", "trainer", "hall"]

    def __init__(self, data=None, *args, **kwargs):
        """
        Нормализует параметр ``date``:
        * отсутствует в запросе            → подставляем сегодняшнюю дату;
        * передан в прошлом / невалиден    → молча заменяем на сегодняшнюю;
        * передан пустой строкой           → оставляем пустым (фильтр по дате снят).

        Также выставляет атрибут ``min`` у виджета, чтобы нативный календарь
        браузера не позволял выбрать прошедшую дату.
        """
        today = timezone.localdate()

        normalized = data.copy() if data is not None else None
        if normalized is not None:
            raw_date = normalized.get("date")
            if raw_date is None:
                # Параметра нет вовсе — по умолчанию показываем «сегодня».
                normalized["date"] = today.isoformat()
            else:
                raw_date = str(raw_date).strip()
                if raw_date:
                    try:
                        parsed = date.fromisoformat(raw_date)
                    except (TypeError, ValueError):
                        parsed = None
                    if parsed is None or parsed < today:
                        # Мягкое исправление: не роняем валидацию, а подставляем сегодня.
                        normalized["date"] = today.isoformat()

        super().__init__(data=normalized, *args, **kwargs)

        # Ограничение выбора в нативном календаре браузера.
        self.form.fields["date"].widget.attrs["min"] = today.isoformat()