from django.conf import settings
from django.db import models

from apps.core.models import TimeStamped


class Plan(TimeStamped):
    FREE, PRO, UNIVERSITY, ENTERPRISE = "free", "pro", "university", "enterprise"
    code = models.SlugField(max_length=20, unique=True)
    name = models.CharField(max_length=60)
    description = models.CharField(max_length=255, blank=True)
    price_cents = models.PositiveIntegerField(default=0)
    currency = models.CharField(max_length=3, default="usd")
    interval = models.CharField(max_length=10, default="month")
    # -1 means unlimited.
    ai_messages_per_month = models.IntegerField(default=30)
    quizzes_per_month = models.IntegerField(default=5)
    documents_max = models.IntegerField(default=3)
    features = models.JSONField(default=list, blank=True)  # e.g. ["advanced_analytics","learning_path"]
    is_public = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order"]

    def __str__(self):
        return self.name

    def has_feature(self, f):
        return f in (self.features or [])


class Subscription(TimeStamped):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PENDING = "pending", "Pending payment"
        CANCELED = "canceled", "Canceled"
        PAST_DUE = "past_due", "Past due"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name="subscriptions")
    university = models.ForeignKey("universities.University", null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    provider = models.CharField(max_length=20, blank=True)
    external_id = models.CharField(max_length=120, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(
            check=(models.Q(user__isnull=False) | models.Q(university__isnull=False)), name="sub_has_owner")]
        indexes = [models.Index(fields=["user", "status"]), models.Index(fields=["university", "status"])]


class Payment(TimeStamped):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE, related_name="payments")
    amount_cents = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="usd")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    provider = models.CharField(max_length=20)
    external_id = models.CharField(max_length=120, blank=True)  # provider reference only; never card data
    checkout_url = models.URLField(blank=True)
