from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.users.models import ClientProfile, TrainerProfile, User


@receiver(post_save, sender=User)
def ensure_role_profile(sender, instance: User, created: bool, **kwargs):
    if instance.role == User.Role.CLIENT:
        ClientProfile.objects.get_or_create(user=instance)
    elif instance.role == User.Role.TRAINER:
        TrainerProfile.objects.get_or_create(user=instance)
