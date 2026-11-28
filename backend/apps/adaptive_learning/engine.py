"""Adaptive engine: decides what to study next, what to revise, and how hard the next item should be.
All outputs are computed from the student's evidence. The AI is never used to decide them."""
from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone

from apps.courses.models import Course, Topic, TopicPrerequisite
from apps.knowledge_engine import bkt
from apps.knowledge_engine.models import StudentKnowledgeState, StudentMistake

from .models import LearningRecommendation, RevisionSchedule

PREREQ_OK = 0.6          # prerequisite counts as met at or above this estimated mastery
PRACTICE_BELOW = 0.75    # topics under this need practice
MINUTES = {"revise": 10, "practice": 15, "prerequisite": 15, "study_next": 20}


def student_topics(student):
    """Topics in the student's active courses; falls back to topics they already practiced."""
    subj = Course.objects.filter(enrollments__student=student, enrollments__status="active").values_list("subjects", flat=True)
    qs = Topic.objects.filter(subject__in=[s for s in subj if s]).select_related("subject")
    if not qs.exists():
        qs = Topic.objects.filter(knowledge_states__student=student).select_related("subject")
    return list(qs.distinct().order_by("subject_id", "order", "id"))


def topic_snapshots(student, topics=None, now=None):
    now = now or timezone.now()
    topics = topics if topics is not None else student_topics(student)
    ids = [t.id for t in topics]
    states = {s.topic_id: s for s in StudentKnowledgeState.objects.filter(student=student, topic_id__in=ids)}
    prereqs = {}
    for l in TopicPrerequisite.objects.filter(topic_id__in=ids):
        prereqs.setdefault(l.topic_id, []).append(l.prerequisite_id)
    sched = {r.topic_id: r for r in RevisionSchedule.objects.filter(student=student, topic_id__in=ids)}
    mistakes = {}
    for m in StudentMistake.objects.filter(student=student, resolved=False, topic_id__in=ids):
        mistakes[m.topic_id] = mistakes.get(m.topic_id, 0) + 1
    snaps = {}
    for t in topics:
        st = states.get(t.id)
        days = (now - st.last_practiced_at).total_seconds() / 86400 if st and st.last_practiced_at else None
        snaps[t.id] = {
            "topic": t, "state": st, "p_known": st.p_known if st else None, "attempts": st.attempts if st else 0,
            "retention": bkt.retention(st.p_known, days, st.stability_days) if st else None, "days_since": days,
            "prereqs": prereqs.get(t.id, []), "schedule": sched.get(t.id), "open_mistakes": mistakes.get(t.id, 0),
        }
    return snaps


def prereq_status(snap, snaps, student=None):
    """Unmet prerequisite topic ids, weakest first. Prerequisites outside the student's scope are looked up."""
    unmet = []
    for pid in snap["prereqs"]:
        p = snaps.get(pid)
        if p is not None:
            pk = p["p_known"]
        else:
            st = StudentKnowledgeState.objects.filter(student=student, topic_id=pid).first() if student else None
            pk = st.p_known if st else None
        if pk is None or pk < PREREQ_OK:
            unmet.append((pk if pk is not None else 0.0, pid))
    return [pid for _, pid in sorted(unmet)]


def build_candidates(student, now=None, basic=False):
    now = now or timezone.now()
    snaps = topic_snapshots(student, now=now)
    cands = []
    for tid, s in snaps.items():
        t, st, sch = s["topic"], s["state"], s["schedule"]
        # 1. Revision due
        if sch and sch.due_at <= now and st and st.attempts:
            overdue = (now - sch.due_at).total_seconds() / 86400
            ret = s["retention"]
            cands.append(dict(topic=t, kind="revise", priority=1.0 + (1 - ret) + min(overdue, 14) / 14,
                              reason=f"Revision is due. Estimated retention is {ret:.0%} ({s['days_since']:.0f} days since you last practiced)"
                                     f"{', and you have open mistakes here' if s['open_mistakes'] else ''}.",
                              evidence={"estimated_retention": round(ret, 3), "p_known": round(st.p_known, 3), "days_since_practice": round(s["days_since"], 1),
                                        "overdue_days": round(overdue, 1), "interval_days": sch.interval_days, "lapses": sch.lapses},
                              difficulty=bkt.target_difficulty(st.p_known, st.attempts)))
            continue
        # 2. Weak practiced topic
        if st and st.attempts and st.p_known < PRACTICE_BELOW:
            unmet = prereq_status(s, snaps, student)
            if unmet and snaps.get(unmet[0]):
                pre = snaps[unmet[0]]
                if pre["p_known"] is not None:  # weak prerequisite explains weakness here
                    cands.append(dict(topic=pre["topic"], kind="prerequisite", priority=0.95 + (1 - pre["p_known"]) * 0.3,
                                      reason=f"'{t.name}' is hard right now ({st.p_known:.0%} estimated mastery) and its prerequisite "
                                             f"'{pre['topic'].name}' is only at {pre['p_known']:.0%}. Strengthen that first.",
                                      evidence={"blocked_topic": t.id, "prerequisite_p_known": round(pre["p_known"], 3), "blocked_p_known": round(st.p_known, 3)},
                                      difficulty=bkt.target_difficulty(pre["p_known"], pre["attempts"])))
                    continue
            mist_txt = f", with {s['open_mistakes']} unresolved mistakes" if s["open_mistakes"] else ""
            cands.append(dict(topic=t, kind="practice", priority=0.6 + (1 - st.p_known) * 0.6 + 0.05 * min(s["open_mistakes"], 5),
                              reason=f"Estimated mastery is {st.p_known:.0%} from {st.attempts} answers ({st.correct} correct)"
                                     f"{mist_txt}. "
                                     f"{'Low evidence, so this is a rough estimate. ' if st.attempts < 3 else ''}More practice is the fastest way to improve.",
                              evidence={"p_known": round(st.p_known, 3), "attempts": st.attempts, "correct": st.correct, "open_mistakes": s["open_mistakes"]},
                              difficulty=bkt.target_difficulty(st.p_known, st.attempts)))
            continue
        # 3. Not started
        if not st or st.attempts == 0:
            unmet = prereq_status(s, snaps, student)
            if unmet:
                pid = unmet[0]
                pre = snaps.get(pid)
                if pre is None or not pre["attempts"]:
                    continue  # that prerequisite is itself unstarted: it gets its own 'study next' entry
                ptopic = pre["topic"] if pre else Topic.objects.get(pk=pid)
                pk = pre["p_known"] if pre else None
                cands.append(dict(topic=ptopic, kind="prerequisite", priority=0.4,
                                  reason=f"Needed before '{t.name}': " + (f"estimated mastery is {pk:.0%}." if pk is not None else "you have no practice on it yet."),
                                  evidence={"unlocks": t.id, "prerequisite_p_known": pk}, difficulty=bkt.target_difficulty(pk or 0, pre["attempts"] if pre else 0)))
            else:
                cands.append(dict(topic=t, kind="study_next", priority=0.3 - 0.0001 * t.order,
                                  reason="New topic with all prerequisites met." if s["prereqs"] else "New topic with no prerequisites.",
                                  evidence={"prerequisites": s["prereqs"]}, difficulty=max(1, min(t.difficulty, 3))))
    # dedupe by topic keeping highest priority
    best = {}
    for c in cands:
        if c["topic"].id not in best or c["priority"] > best[c["topic"].id]["priority"]:
            best[c["topic"].id] = c
    return sorted(best.values(), key=lambda c: -c["priority"])


def generate_plan(student, plan_date=None, now=None, basic=False, refresh=False):
    """Creates (or returns) the day's plan sized to the student's daily goal."""
    now = now or timezone.now()
    plan_date = plan_date or now.date()
    existing = LearningRecommendation.objects.filter(student=student, plan_date=plan_date)
    if existing.exists() and not refresh:
        return list(existing.select_related("topic__subject"))
    existing.filter(status=LearningRecommendation.Status.PENDING).delete()
    done_topics = set(existing.values_list("topic_id", flat=True))
    goal = getattr(getattr(student, "student_profile", None), "daily_goal_minutes", 30) or 30
    limit = 3 if basic else 8
    used, picked = 0, []
    for c in build_candidates(student, now):
        if c["topic"].id in done_topics:
            continue
        m = MINUTES[c["kind"]]
        if picked and used + m > goal:
            continue
        picked.append(c)
        used += m
        if len(picked) >= limit:
            break
    LearningRecommendation.objects.bulk_create([
        LearningRecommendation(student=student, topic=c["topic"], kind=c["kind"], reason=c["reason"], evidence=c["evidence"],
                               priority=round(c["priority"], 4), target_difficulty=c["difficulty"], plan_date=plan_date)
        for c in picked])
    return list(LearningRecommendation.objects.filter(student=student, plan_date=plan_date).select_related("topic__subject"))


def revision_overview(student, now=None):
    now = now or timezone.now()
    out = []
    for r in RevisionSchedule.objects.filter(student=student).select_related("topic__subject").order_by("due_at"):
        st = StudentKnowledgeState.objects.filter(student=student, topic=r.topic).first()
        days = (now - st.last_practiced_at).total_seconds() / 86400 if st and st.last_practiced_at else None
        ret = bkt.retention(st.p_known, days, st.stability_days) if st else None
        out.append({"topic": r.topic_id, "topic_name": r.topic.name, "subject_name": r.topic.subject.name,
                    "due_at": r.due_at, "is_due": r.due_at <= now, "interval_days": round(r.interval_days, 2),
                    "repetitions": r.repetitions, "lapses": r.lapses, "last_result": r.last_result,
                    "measured_recall_at_last_review": r.retention_before_last,
                    "estimated_retention_now": round(ret, 3) if ret is not None else None})
    return out


def learning_path(student, subject_id=None, now=None):
    """Topological ordering of topics with a status per topic."""
    topics = [t for t in student_topics(student) if not subject_id or t.subject_id == int(subject_id)]
    snaps = topic_snapshots(student, topics, now)
    order, seen = [], set()

    def visit(tid, stack=()):
        if tid in seen or tid in stack or tid not in snaps:
            return
        for p in snaps[tid]["prereqs"]:
            visit(p, stack + (tid,))
        seen.add(tid)
        order.append(tid)

    for t in topics:
        visit(t.id)
    path, next_marked = [], False
    for tid in order:
        s = snaps[tid]
        unmet = prereq_status(s, snaps, student)
        lvl = bkt.mastery_level(s["p_known"], s["attempts"]) if s["state"] else "not_started"
        if unmet:
            status = "locked"
        elif lvl in ("mastered", "proficient"):
            status = "done"
        elif not next_marked:
            status, next_marked = "next", True
        else:
            status = "available"
        path.append({"topic": tid, "name": s["topic"].name, "subject": s["topic"].subject_id, "subject_name": s["topic"].subject.name,
                     "status": status, "level": lvl, "p_known": round(s["p_known"], 3) if s["p_known"] is not None else None,
                     "attempts": s["attempts"], "prerequisites": s["prereqs"], "blocked_by": unmet})
    return path
