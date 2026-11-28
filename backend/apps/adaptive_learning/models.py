from django.conf import settings
from django.db import models


class LearningRecommendation(models.Model):
    class Kind(models.TextChoices):
        STUDY_NEXT = "study_next", "Study next"
        REVISE = "revise", "Revise"
        PRACTICE = "practice", "Practice"
        PREREQUISITE = "prerequisite", "Fix prerequisite first"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        DONE = "done", "Done"
        DISMISSED = "dismissed", "Dismissed"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recommendations")
    topic = models.ForeignKey("courses.Topic", on_delete=models.CASCADE, related_name="recommendations")
    kind = models.CharField(max_length=14, choices=Kind.choices)
    reason = models.TextField()
    evidence = models.JSONField(default=dict, blank=True)
    priority = models.FloatField(default=0)
    target_difficulty = models.PositiveSmallIntegerField(default=2)
    plan_date = models.DateField(db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["plan_date", "-priority"]
        indexes = [models.Index(fields=["student", "plan_date", "status"])]


class RevisionSchedule(models.Model):
    """SM-2 style schedule, one row per student per topic."""
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="revision_schedules")
    topic = models.ForeignKey("courses.Topic", on_delete=models.CASCADE, related_name="revision_schedules")
    due_at = models.DateTimeField(db_index=True)
    interval_days = models.FloatField(default=1.0)
    ease = models.FloatField(default=2.5)
    repetitions = models.PositiveIntegerField(default=0)
    lapses = models.PositiveIntegerField(default=0)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    last_result = models.FloatField(null=True, blank=True)  # 0..1
    retention_before_last = models.FloatField(null=True, blank=True)  # measured recall at last revision

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "topic"], name="uniq_revision_student_topic")]
        indexes = [models.Index(fields=["student", "due_at"])]
