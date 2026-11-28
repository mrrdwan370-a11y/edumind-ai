from celery import shared_task
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.notifications.models import Notification

from .models import RevisionSchedule


@shared_task
def notify_due_revisions():
    """Create one revision notification per student per day for topics that are due."""
    now = timezone.now()
    today = now.date().isoformat()
    created = 0
    due = RevisionSchedule.objects.filter(due_at__lte=now, student__is_active=True, student__role=Role.STUDENT).select_related("topic")
    by_student = {}
    for r in due:
        by_student.setdefault(r.student_id, []).append(r.topic.name)
    for sid, names in by_student.items():
        _, c = Notification.objects.get_or_create(
            user_id=sid, dedupe_key=f"revision:{today}",
            defaults={"kind": "revision", "title": f"{len(names)} topic{'s' if len(names) != 1 else ''} due for revision",
                      "body": ", ".join(names[:5])})
        created += int(c)
    return created
