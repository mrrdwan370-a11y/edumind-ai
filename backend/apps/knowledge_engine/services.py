from django.db import transaction
from django.utils import timezone

from . import bkt
from .models import StudentKnowledgeState, StudentMistake

CORRECT_THRESHOLD = 0.7  # score at or above counts as "correct" for accuracy counters


def get_state(student, topic):
    state, _ = StudentKnowledgeState.objects.get_or_create(student=student, topic=topic)
    return state


@transaction.atomic
def record_answer(student, question, score, response_time_ms=None, confidence=None, response_text="", now=None):
    """Apply one graded answer to the student's knowledge model. Returns the updated state or None if the
    question has no topic (nothing to attribute the evidence to)."""
    now = now or timezone.now()
    topic = question.topic
    if topic is None:
        return None
    state, _ = StudentKnowledgeState.objects.select_for_update().get_or_create(student=student, topic=topic)
    params = bkt.question_params(question.qtype, len(question.options or []) or 4)
    # Decay stability and measure retention at the moment of this attempt (before applying new evidence).
    days = (now - state.last_practiced_at).total_seconds() / 86400 if state.last_practiced_at else None
    state.p_known = bkt.update(state.p_known, score, params["slip"], params["guess"], state.p_transit)
    state.p_slip, state.p_guess = params["slip"], params["guess"]
    state.attempts += 1
    correct = score >= CORRECT_THRESHOLD
    state.correct += int(correct)
    if response_time_ms:
        state.total_response_ms += int(response_time_ms)
        state.timed_attempts += 1
    if confidence:
        state.confidence_sum += int(confidence)
        state.confidence_count += 1
    state.stability_days = bkt.update_stability(state.stability_days, score)
    state.last_practiced_at = now
    state.save()

    if not correct:
        m, created = StudentMistake.objects.get_or_create(
            student=student, question=question, defaults={"topic": topic, "last_response": response_text[:2000]})
        if not created:
            m.occurrences += 1
            m.last_response = response_text[:2000]
            m.resolved = False
            m.save()
    else:
        StudentMistake.objects.filter(student=student, question=question, resolved=False).update(resolved=True)

    from apps.adaptive_learning.scheduler import on_practice
    on_practice(student, topic, score, days_since=days, now=now)
    return state


def topic_summary(state, now=None):
    now = now or timezone.now()
    days = (now - state.last_practiced_at).total_seconds() / 86400 if state.last_practiced_at else None
    ret = bkt.retention(state.p_known, days, state.stability_days)
    return {
        "topic": state.topic_id, "topic_name": state.topic.name, "subject": state.topic.subject_id,
        "measured": {  # raw counts from the student's own answers
            "attempts": state.attempts, "correct": state.correct,
            "accuracy": state.accuracy, "avg_response_ms": state.avg_response_ms,
            "avg_confidence": state.avg_confidence, "last_practiced_at": state.last_practiced_at,
        },
        "estimated": {  # model output, not observed directly
            "p_known": round(state.p_known, 4),
            "retention_now": round(ret, 4),
            "predicted_next_correct": round(bkt.expected_correct(state.p_known, state.p_slip, state.p_guess), 4),
            "level": bkt.mastery_level(state.p_known, state.attempts),
            "evidence_sufficient": state.attempts >= 3,
        },
    }


METHOD_DESCRIPTION = {
    "model": "Bayesian Knowledge Tracing (BKT) per student and topic.",
    "p_known": "Estimated probability that you have learned the topic. It starts at a prior of 0.20 and is updated "
               "after each graded answer with Bayes' rule using slip and guess probabilities, then a small learning "
               "probability is added.",
    "slip_guess": "Guess chance depends on the question type (for example 1 over the number of options for multiple "
                  "choice). Slip is 10 to 15 percent.",
    "partial_credit": "Partially correct answers blend the right and wrong updates by the score. This is an approximation.",
    "measured_vs_estimated": "Attempts, correct counts, accuracy, response time and confidence are measured from your "
                             "answers. p_known, retention and predicted correctness are model estimates.",
    "retention": "Retention is p_known multiplied by exp(-days since practice / stability). Stability grows after "
                 "successful recall and shrinks after mistakes. It is an estimate, not a measurement.",
    "levels": "Levels need at least 3 answers on a topic. mastered >= 0.95, proficient >= 0.75, developing >= 0.40, "
              "otherwise struggling. With fewer answers the level is 'unrated'.",
}
