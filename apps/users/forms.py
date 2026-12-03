import re
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from apps.users.models import ClientProfile, User


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    if len(digits) < 10 or len(digits) > 15:
        raise forms.ValidationError("Введите корректный номер телефона (например, +79991234567).")
    return f"+{digits}"


class ClientRegistrationForm(UserCreationForm):
    consent = forms.BooleanField(
        label="Согласен на обработку персональных данных",
        required=True,
    )
    birth_date = forms.DateField(
        label="Дата рождения",
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )
    health_notes = forms.CharField(
        label="Ограничения по здоровью (при наличии)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )

    class Meta:
        model = User
        fields = ("full_name", "email", "phone", "password1", "password2")
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Иванова Мария Сергеевна"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "client@example.ru"}),
            "phone": forms.TextInput(attrs={"class": "form-control", "placeholder": "+79991234567"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs.update({"class": "form-control"})
        self.fields["password2"].widget.attrs.update({"class": "form-control"})

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if User.objects.filter(phone=phone).exists():
            raise forms.ValidationError("Пользователь с таким номером телефона уже зарегистрирован.")
        return phone

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.CLIENT
        if commit:
            user.save()
            profile, _ = ClientProfile.objects.get_or_create(user=user)
            profile.birth_date = self.cleaned_data.get("birth_date")
            profile.health_notes = self.cleaned_data.get("health_notes", "")
            profile.save()
        return user


class UserLoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Электронная почта",
        widget=forms.EmailInput(attrs={"class": "form-control", "autofocus": True}),
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )


class ProfileUpdateForm(forms.ModelForm):
    birth_date = forms.DateField(
        label="Дата рождения",
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )
    health_notes = forms.CharField(
        label="Ограничения по здоровью",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
    )

    class Meta:
        model = User
        fields = ("full_name", "phone")
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if hasattr(self.instance, "client_profile"):
            self.fields["birth_date"].initial = self.instance.client_profile.birth_date
            self.fields["health_notes"].initial = self.instance.client_profile.health_notes

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if User.objects.exclude(pk=self.instance.pk).filter(phone=phone).exists():
            raise forms.ValidationError("Этот номер телефона уже используется.")
        return phone

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit and user.role == User.Role.CLIENT:
            profile, _ = ClientProfile.objects.get_or_create(user=user)
            profile.birth_date = self.cleaned_data.get("birth_date")
            profile.health_notes = self.cleaned_data.get("health_notes", "")
            profile.save()
        return user
