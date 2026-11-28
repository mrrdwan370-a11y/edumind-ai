"""Analytics computed only from recorded evidence. Where evidence is thin the value is null and says why."""
from collections import defaultdict
from datetime import timedelta

from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.adaptive_learning import engine
from apps.assessments.models import Answer, QuizAttempt
from apps.courses.models import Topic
from apps.knowledge_engine import bkt
from apps.knowledge_engine.models import StudentKnowledgeState, StudentMistake
from apps.students.models import LearningSession

MIN_FOR_TREND = 5


def _week_start(d):
    return d - timedelta(days=d.weekday())


def graded_answers(student, since=None):
    qs = Answer.objects.filter(attempt__student=student, score__isnull=False)
    return qs.filter(answered_at__gte=since) if since else qs


def accuracy(qs):
    n = qs.count()
    if not n:
        return None, 0
    return qs.filter(score__gte=0.7).count() / n, n


def study_minutes(student, since=None):
    qs = LearningSession.objects.filter(student=student)
    if since:
        qs = qs.filter(started_at__gte=since)
    return round((qs.aggregate(s=Sum("duration_seconds"))["s"] or 0) / 60, 1)


def weekly_activity(student, weeks=8, now=None):
    now = now or timezone.now()
    start = _week_start(now.date()) - timedelta(weeks=weeks - 1)
    cutoff = timezone.make_aware(timezone.datetime.combine(start, timezone.datetime.min.time()))
    rows = defaultdict(lambda: {"answers": 0, "correct": 0, "minutes": 0.0})
    for a in graded_answers(student, cutoff).values("answered_at", "score"):
        w = _week_start(a["answered_at"].date())
        rows[w]["answers"] += 1
        rows[w]["correct"] += int(a["score"] >= 0.7)
    for s in LearningSession.objects.filter(student=student, started_at__gte=cutoff).values("started_at", "duration_seconds"):
        rows[_week_start(s["started_at"].date())]["minutes"] += s["duration_seconds"] / 60
    out = []
    for i in range(weeks):
        w = start + timedelta(weeks=i)
        r = rows[w]
        out.append({"week_start": w, "answers": r["answers"], "accuracy": round(r["correct"] / r["answers"], 3) if r["answers"] else None,
                    "study_minutes": round(r["minutes"], 1)})
    return out


def accuracy_trend(student, days=30, now=None):
    now = now or timezone.now()
    since = now - timedelta(days=days)
    by_day = defaultdict(lambda: [0, 0])
    for a in graded_answers(student, since).values("answered_at", "score"):
        d = a["answered_at"].date()
        by_day[d][0] += 1
        by_day[d][1] += int(a["score"] >= 0.7)
    return [{"date": d, "answers": n, "accuracy": round(c / n, 3)} for d, (n, c) in sorted(by_day.items())]


def improvement(student, window=14, now=None):
    now = now or timezone.now()
    recent_qs = graded_answers(student, now - timedelta(days=window))
    prev_qs = graded_answers(student, now - timedelta(days=2 * window)).exclude(answered_at__gte=now - timedelta(days=window))
    ra, rn = accuracy(recent_qs)
    pa, pn = accuracy(prev_qs)
    if rn < MIN_FOR_TREND or pn < MIN_FOR_TREND:
        return {"rate": None, "recent_accuracy": ra, "previous_accuracy": pa, "recent_n": rn, "previous_n": pn,
                "note": f"Needs at least {MIN_FOR_TREND} graded answers in each {window}-day window."}
    return {"rate": round(ra - pa, 3), "recent_accuracy": round(ra, 3), "previous_accuracy": round(pa, 3), "recent_n": rn, "previous_n": pn,
            "note": "Change in accuracy (percentage points as a fraction) between the last window and the one before."}


def weaknesses(student, limit=8):
    out = []
    states = StudentKnowledgeState.objects.filter(student=student, attempts__gte=3, p_known__lt=0.5).select_related("topic__subject").order_by("p_known")[:limit]
    for s in states:
        out.append({"topic": s.topic_id, "topic_name": s.topic.name, "subject_name": s.topic.subject.name,
                    "estimated_mastery": round(s.p_known, 3), "attempts": s.attempts, "correct": s.correct,
                    "open_mistakes": StudentMistake.objects.filter(student=student, topic=s.topic, resolved=False).count()})
    return out


def progress(student, advanced, now=None):
    now = now or timezone.now()
    topics = engine.student_topics(student)
    states = list(StudentKnowledgeState.objects.filter(student=student, topic__in=topics, attempts__gt=0).select_related("topic__subject"))
    acc, n = accuracy(graded_answers(student))
    out = {
        "overall": {
            "topics_in_scope": len(topics), "topics_practiced": len(states),
            "mean_estimated_mastery": round(sum(s.p_known for s in states) / len(states), 3) if states else None,
            "mastered_topics": sum(1 for s in states if bkt.mastery_level(s.p_known, s.attempts) == "mastered"),
            "answers_graded": n, "accuracy": round(acc, 3) if acc is not None else None,
            "quizzes_completed": QuizAttempt.objects.filter(student=student, status="completed").count(),
            "study_minutes_total": study_minutes(student), "study_minutes_7d": study_minutes(student, now - timedelta(days=7)),
            "note": "Accuracy and counts are measured. Mastery is an estimate from the knowledge model.",
        },
        "weekly_activity": weekly_activity(student, now=now),
        "plan": None,
    }
    if advanced:
        by_subject = defaultdict(list)
        for s in states:
            by_subject[s.topic.subject.name].append(s)
        out["advanced"] = {
            "locked": False,
            "mastery_by_subject": [{"subject": k, "topics_practiced": len(v), "mean_estimated_mastery": round(sum(x.p_known for x in v) / len(v), 3)} for k, v in by_subject.items()],
            "topic_performance": [{"topic": s.topic_id, "topic_name": s.topic.name, "subject_name": s.topic.subject.name, "attempts": s.attempts,
                                   "accuracy": round(s.accuracy, 3), "estimated_mastery": round(s.p_known, 3),
                                   "avg_response_ms": round(s.avg_response_ms) if s.avg_response_ms else None,
                                   "avg_confidence": round(s.avg_confidence, 2) if s.avg_confidence else None,
                                   "level": bkt.mastery_level(s.p_known, s.attempts)} for s in sorted(states, key=lambda x: x.p_known)],
            "accuracy_trend": accuracy_trend(student, now=now),
            "improvement": improvement(student, now=now),
            "weaknesses": weaknesses(student),
        }
    else:
        out["advanced"] = {"locked": True, "detail": "Advanced analytics are part of the Pro plan."}
    return out


def history(student, limit=30):
    atts = QuizAttempt.objects.filter(student=student).select_related("quiz").order_by("-started_at")[:limit]
    return {"attempts": [{"id": a.id, "quiz": a.quiz.title, "status": a.status, "score": a.score, "started_at": a.started_at,
                          "completed_at": a.completed_at} for a in atts],
            "sessions": list(LearningSession.objects.filter(student=student).order_by("-started_at").values(
                "id", "kind", "started_at", "duration_seconds", "topic__name")[:limit])}


# ---------- class / institution level ----------
def course_analytics(course, now=None):
    now = now or timezone.now()
    topics = list(Topic.objects.filter(subject__in=course.subjects.all()).select_related("subject"))
    student_ids = list(course.enrollments.filter(status="active").values_list("student_id", flat=True))
    states = StudentKnowledgeState.objects.filter(student_id__in=student_ids, topic__in=topics, attempts__gt=0)
    per_student = {}
    for sid in student_ids:
        sts = [s for s in states if s.student_id == sid]
        a = Answer.objects.filter(attempt__student_id=sid, score__isnull=False, question__topic__in=topics)
        acc, n = accuracy(a)
        last = a.order_by("-answered_at").values_list("answered_at", flat=True).first()
        per_student[sid] = {"answers": n, "accuracy": acc, "mean_mastery": (sum(s.p_known for s in sts) / len(sts)) if sts else None,
                            "topics_practiced": len(sts), "last_active": last}
    from apps.accounts.models import User
    users = {u.id: u for u in User.objects.filter(id__in=student_ids)}
    students = [{"student": sid, "email": users[sid].email, "name": users[sid].full_name,
                 **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()},
                 "at_risk": bool(d["answers"] >= 5 and ((d["accuracy"] or 0) < 0.5 or (d["mean_mastery"] or 0) < 0.4)),
                 "inactive_7d": d["last_active"] is None or d["last_active"] < now - timedelta(days=7)}
                for sid, d in per_student.items()]
    topic_rows = []
    for t in topics:
        sts = [s for s in states if s.topic_id == t.id]
        if sts:
            att = sum(s.attempts for s in sts)
            topic_rows.append({"topic": t.id, "topic_name": t.name, "subject_name": t.subject.name, "students": len(sts),
                               "mean_estimated_mastery": round(sum(s.p_known for s in sts) / len(sts), 3),
                               "accuracy": round(sum(s.correct for s in sts) / att, 3) if att else None, "answers": att,
                               "struggling_students": sum(1 for s in sts if s.attempts >= 3 and s.p_known < 0.4)})
    topic_rows.sort(key=lambda r: r["mean_estimated_mastery"])
    return {"course": course.id, "title": course.title, "enrolled": len(student_ids),
            "active_7d": sum(1 for s in students if not s["inactive_7d"]),
            "students": sorted(students, key=lambda s: (not s["at_risk"], s["mean_mastery"] if s["mean_mastery"] is not None else 2)),
            "weak_topics": topic_rows[:8], "all_topics": topic_rows,
            "note": "Mastery values are knowledge-model estimates. 'At risk' needs at least 5 graded answers."}
