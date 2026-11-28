from django.core.management.base import BaseCommand

from apps.adaptive_learning.tasks import notify_due_revisions


class Command(BaseCommand):
    help = "Create revision-due notifications (run daily from cron or Celery beat)."

    def handle(self, *a, **kw):
        self.stdout.write(f"created {notify_due_revisions()} notifications")
