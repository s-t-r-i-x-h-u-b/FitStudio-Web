from django import forms
from django.utils import timezone

from apps.subscriptions.models import Payment, SubscriptionPlan


class SellSubscriptionForm(forms.Form):
    plan = forms.ModelChoiceField(
        label="Тарифный план",
        queryset=SubscriptionPlan.objects.filter(is_active=True),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    start_date = forms.DateField(
        label="Дата активации",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )
    payment_method = forms.ChoiceField(
        label="Способ оплаты",
        choices=Payment.Method.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class FreezeSubscriptionForm(forms.Form):
    start_date = forms.DateField(
        label="Начало заморозки",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )
    end_date = forms.DateField(
        label="Окончание заморозки",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )

    def clean(self):
        cleaned = super().clean()
        s, e = cleaned.get("start_date"), cleaned.get("end_date")
        if s and e and e < s:
            raise forms.ValidationError("Дата окончания заморозки не может быть раньше даты начала.")
        return cleaned
