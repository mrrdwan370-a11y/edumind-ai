"""Spaced repetition: SM-2 style scheduling, adapted to graded scores in [0,1]."""
from datetime import timedelta

from django.utils import timezone

from .models import RevisionSchedule

SAME_SESSION = timedelta(hours=6)
MAX_INTERVAL_DAYS = 180


def sm2_update(interval, ease, repetitions, score):
    """Pure SM-2 step. quality q = 5 * score. Returns (interval_days, ease, repetitions, lapsed)."""
    q = 5 * max(0.0, min(1.0, score))
    if q >= 3.5:  # score >= 0.7 counts as successful recall
        if repetitions == 0:
            interval = 1.0
        elif repetitions == 1:
            interval = 3.0
        else:
            interval = interval * ease
        ease = max(1.3, ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
        return min(interval, MAX_INTERVAL_DAYS), ease, repetitions + 1, False
    return 1.0, max(1.3, ease - 0.2), 0, True


def on_practice(student, topic, score, days_since=None, now=None):
    now = now or timezone.now()
    sch, created = RevisionSchedule.objects.get_or_create(student=student, topic=topic, defaults={"due_at": now})
    same_session = (not created and sch.last_reviewed_at is not None and now - sch.last_reviewed_at < SAME_SESSION)
    if same_session:
        # Several answers in one sitting count as one review. A bad answer still pulls the next review closer.
        sch.last_result = score
        if score < 0.7:
            sch.due_at = min(sch.due_at, now + timedelta(days=1))
            sch.ease = max(1.3, sch.ease - 0.05)
        sch.save()
        return sch
    was_due = (not created) and sch.due_at <= now
    if was_due or (not created and sch.repetitions > 0):
        sch.retention_before_last = score  # a measured recall check after a gap
    interval, ease, reps, lapsed = sm2_update(sch.interval_days, sch.ease, sch.repetitions, score)
    sch.interval_days, sch.ease, sch.repetitions = interval, ease, reps
    sch.lapses += int(lapsed)
    sch.last_reviewed_at, sch.last_result = now, score
    sch.due_at = now + timedelta(days=interval)
    sch.save()
    return sch
