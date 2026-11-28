from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStamped

P = [MinValueValidator(0.0), MaxValueValidator(1.0)]


class StudentKnowledgeState(TimeStamped):
    """Per student per topic Bayesian Knowledge Tracing state plus raw evidence counters."""
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="knowledge_states")
    topic = models.ForeignKey("courses.Topic", on_delete=models.CASCADE, related_name="knowledge_states")
    p_known = models.FloatField(validators=P, default=0.2)    # P(L): estimated probability the skill is learned
    p_init = models.FloatField(validators=P, default=0.2)
    p_transit = models.FloatField(validators=P, default=0.15)
    p_slip = models.FloatField(validators=P, default=0.1)
    p_guess = models.FloatField(validators=P, default=0.2)
    attempts = models.PositiveIntegerField(default=0)         # measured
    correct = models.PositiveIntegerField(default=0)          # measured
    total_response_ms = models.BigIntegerField(default=0)
    timed_attempts = models.PositiveIntegerField(default=0)
    confidence_sum = models.PositiveIntegerField(default=0)
    confidence_count = models.PositiveIntegerField(default=0)
    last_practiced_at = models.DateTimeField(null=True, blank=True)
    stability_days = models.FloatField(default=1.0)           # memory half-life driver for retention estimate

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "topic"], name="uniq_state_student_topic")]
        indexes = [models.Index(fields=["student", "p_known"])]

    @property
    def accuracy(self):
        return self.correct / self.attempts if self.attempts else None

    @property
    def avg_response_ms(self):
        return self.total_response_ms / self.timed_attempts if self.timed_attempts else None

    @property
    def avg_confidence(self):
        return self.confidence_sum / self.confidence_count if self.confidence_count else None


class StudentMistake(TimeStamped):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mistakes")
    topic = models.ForeignKey("courses.Topic", null=True, blank=True, on_delete=models.SET_NULL, related_name="mistakes")
    question = models.ForeignKey("assessments.Question", on_delete=models.CASCADE, related_name="mistakes")
    last_response = models.TextField(blank=True)
    occurrences = models.PositiveIntegerField(default=1)
    resolved = models.BooleanField(default=False)
    analysis = models.TextField(blank=True)  # AI analysis, empty unless generated
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "question"], name="uniq_mistake_student_question")]
        indexes = [models.Index(fields=["student", "resolved"])]
