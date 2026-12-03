from django import forms
from apps.studio.models import Direction, Hall, TrialRequest


class TrialRequestForm(forms.ModelForm):
    class Meta:
        model = TrialRequest
        fields = ("client_name", "phone", "direction")
        widgets = {
            "client_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ваше имя"}),
            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "+79991234567",
                "type": "tel",
                "pattern": r"^\+?[0-9\s\-\(\)]{10,20}$",
                "title": "Введите номер в формате +79991234567",
            }),
            "direction": forms.Select(attrs={"class": "form-select"}),
        }


class HallForm(forms.ModelForm):
    class Meta:
        model = Hall
        fields = ("name", "max_capacity", "description", "is_active")
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "max_capacity": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class DirectionForm(forms.ModelForm):
    class Meta:
        model = Direction
        fields = ("title", "level", "duration_minutes", "description")
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "level": forms.Select(attrs={"class": "form-select"}),
            "duration_minutes": forms.NumberInput(attrs={"class": "form-control", "min": 15}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }
