"""Plan resolution, usage metering and limit enforcement."""
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import APIException

from .models import Plan, Subscription


class LimitExceeded(APIException):
    status_code = 402
    default_code = "plan_limit_exceeded"
    default_detail = "Plan limit reached."


class FeatureLocked(APIException):
    status_code = 402
    default_code = "feature_locked"
    default_detail = "This feature requires a higher plan."


def _live(qs):
    """Active subscriptions, plus canceled ones until the paid period ends."""
    now = timezone.now()
    active = Q(status=Subscription.Status.ACTIVE) & (Q(current_period_end__isnull=True) | Q(current_period_end__gte=now))
    canceled = Q(status=Subscription.Status.CANCELED, current_period_end__gte=now)
    return qs.filter(active | canceled)


def get_plan(user):
    sub = _live(Subscription.objects.filter(user=user)).select_related("plan").order_by("-plan__sort_order").first()
    if not sub and user.university_id:
        sub = _live(Subscription.objects.filter(university_id=user.university_id)).select_related("plan").first()
    return sub.plan if sub else Plan.objects.get(code=Plan.FREE)


def month_start():
    n = timezone.now()
    return n.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


# metric -> (AIUsageLog.feature, Plan attribute)
METRICS = {"ai_messages": ("tutor", "ai_messages_per_month"), "quizzes": ("quiz_attempt", "quizzes_per_month")}


def usage_count(user, metric):
    from apps.ai_tutor.models import AIUsageLog
    feature, _ = METRICS[metric]
    if metric == "quizzes":  # quizzes = quiz attempts started this month
        from apps.assessments.models import QuizAttempt
        return QuizAttempt.objects.filter(student=user, started_at__gte=month_start()).count()
    return AIUsageLog.objects.filter(user=user, feature=feature, success=True, created_at__gte=month_start()).count()


def usage_summary(user):
    plan = get_plan(user)
    out = {"plan": plan.code, "plan_name": plan.name, "features": plan.features, "period_start": month_start()}
    for m, (_, attr) in METRICS.items():
        limit = getattr(plan, attr)
        used = usage_count(user, m)
        out[m] = {"used": used, "limit": None if limit < 0 else limit, "remaining": None if limit < 0 else max(limit - used, 0)}
    return out


def enforce_limit(user, metric):
    plan = get_plan(user)
    limit = getattr(plan, METRICS[metric][1])
    if limit >= 0 and usage_count(user, metric) >= limit:
        raise LimitExceeded(f"You reached the {plan.name} plan limit of {limit} {metric.replace('_', ' ')} this month. Upgrade to continue.")


def require_feature(user, feature):
    plan = get_plan(user)
    if not plan.has_feature(feature):
        raise FeatureLocked(f"'{feature}' is not included in the {plan.name} plan.")
