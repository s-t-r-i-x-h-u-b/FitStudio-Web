from django import forms

from apps.schedule.models import TrainingSession
from apps.schedule.services import validate_session_conflicts
from apps.studio.models import Direction, Hall
from apps.users.models import User


class TrainingSessionForm(forms.ModelForm):
    class Meta:
        model = TrainingSession
        fields = (
            "direction",
            "trainer",
            "hall",
            "start_time",
            "end_time",
            "capacity",
            "cancel_deadline_hours",
            "status",
        )
        widgets = {
            "direction": forms.Select(attrs={"class": "form-select"}),
            "trainer": forms.Select(attrs={"class": "form-select"}),
            "hall": forms.Select(attrs={"class": "form-select"}),
            "start_time": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local", "class": "form-control"},
            ),
            "end_time": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local", "class": "form-control"},
            ),
            "capacity": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "cancel_deadline_hours": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "status": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["trainer"].queryset = User.objects.filter(
            role=User.Role.TRAINER, is_active=True
        )
        self.fields["hall"].queryset = Hall.objects.filter(is_active=True)
        self.fields["direction"].queryset = Direction.objects.all()

    def clean(self):
        cleaned = super().clean()
        hall = cleaned.get("hall")
        trainer = cleaned.get("trainer")
        start_time = cleaned.get("start_time")
        end_time = cleaned.get("end_time")
        capacity = cleaned.get("capacity")
        status = cleaned.get("status")

        if hall and trainer and start_time and end_time and status == TrainingSession.Status.SCHEDULED:
            validate_session_conflicts(
                hall_id=hall.pk,
                trainer_id=trainer.pk,
                start_time=start_time,
                end_time=end_time,
                capacity=capacity,
                exclude_session_id=self.instance.pk,
            )
        return cleaned
