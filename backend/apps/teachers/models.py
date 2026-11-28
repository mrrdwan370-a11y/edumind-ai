from django.conf import settings
from django.db import models

from apps.core.models import TimeStamped


class TeacherProfile(TimeStamped):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teacher_profile")
    title = models.CharField(max_length=80, blank=True)
    bio = models.TextField(blank=True)

    def __str__(self):
        return f"TeacherProfile<{self.user_id}>"
