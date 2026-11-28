from django.conf import settings
from django.db import models

from apps.core.models import TimeStamped


class StudentProfile(TimeStamped):
    class Style(models.TextChoices):
        UNSPECIFIED = "unspecified", "No preference"
        VISUAL = "visual", "Visual"
        READING = "reading", "Reading/writing"
        EXAMPLES = "examples", "Worked examples"
        PRACTICE = "practice", "Practice first"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student_profile")
    grade_level = models.CharField(max_length=60, blank=True)
    goals = models.TextField(blank=True)
    preferred_style = models.CharField(max_length=20, choices=Style.choices, default=Style.UNSPECIFIED)
    daily_goal_minutes = models.PositiveSmallIntegerField(default=30)
    timezone = models.CharField(max_length=60, default="UTC")
    onboarding_complete = models.BooleanField(default=False)

    def __str__(self):
        return f"Profile<{self.user_id}>"


class LearningSession(models.Model):
    class Kind(models.TextChoices):
        TUTOR = "tutor", "AI tutor"
        QUIZ = "quiz", "Quiz"
        REVISION = "revision", "Revision"
        READING = "reading", "Reading"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learning_sessions")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    subject = models.ForeignKey("courses.Subject", null=True, blank=True, on_delete=models.SET_NULL)
    topic = models.ForeignKey("courses.Topic", null=True, blank=True, on_delete=models.SET_NULL)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["student", "-started_at"])]
