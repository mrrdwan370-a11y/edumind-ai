"""Bayesian Knowledge Tracing (Corbett & Anderson, 1995), pure functions with no Django dependency.

State: p = P(L), the probability the student has learned the skill.
Parameters per observation:
    slip   = P(wrong | learned)
    guess  = P(right | not learned)
    transit= P(learn between opportunities)

Update after an observation with correctness c (1 = right, 0 = wrong):
    P(L | right) = p(1-slip) / (p(1-slip) + (1-p)guess)
    P(L | wrong) = p*slip   / (p*slip   + (1-p)(1-guess))
    p_next       = P(L | obs) + (1 - P(L | obs)) * transit

For partial credit s in [0,1] (e.g. a graded short answer) the posterior is the s-weighted
blend of the two cases. That is a documented approximation, not standard BKT.
"""
import math

EPS = 1e-6
MASTERY_THRESHOLD = 0.95  # conventional BKT mastery criterion


def clamp(x, lo=EPS, hi=1 - EPS):
    return max(lo, min(hi, x))


def posterior(p, correct_weight, slip, guess):
    p = clamp(p)
    slip, guess = clamp(slip, hi=0.5), clamp(guess, hi=0.6)
    post_right = p * (1 - slip) / (p * (1 - slip) + (1 - p) * guess)
    post_wrong = p * slip / (p * slip + (1 - p) * (1 - guess))
    s = max(0.0, min(1.0, correct_weight))
    return s * post_right + (1 - s) * post_wrong


def update(p, score, slip, guess, transit):
    post = posterior(p, score, slip, guess)
    return clamp(post + (1 - post) * clamp(transit))


def question_params(qtype, n_options=4):
    """Slip and guess depend on how easy the item is to answer by chance."""
    if qtype == "mcq":
        guess = 1.0 / max(2, min(n_options, 6))
        return {"slip": 0.10, "guess": guess}
    if qtype == "tf":
        return {"slip": 0.10, "guess": 0.5}
    if qtype == "short":
        return {"slip": 0.10, "guess": 0.05}
    return {"slip": 0.15, "guess": 0.03}  # multi-step problems


def retention(p_known, days_since, stability_days):
    """Estimated probability of recalling the topic now: P(L) decayed by an exponential forgetting curve."""
    if days_since is None or days_since <= 0:
        return p_known
    return p_known * math.exp(-days_since / max(stability_days, 0.1))


def update_stability(stability, score):
    """Memory stability grows when recall succeeds and drops after a lapse."""
    if score >= 0.7:
        return min(stability * (1.5 + 0.5 * score), 365.0)
    return max(stability * 0.6, 0.5)


def mastery_level(p, attempts):
    if attempts < 3:
        return "unrated"  # not enough evidence to classify
    if p >= MASTERY_THRESHOLD:
        return "mastered"
    if p >= 0.75:
        return "proficient"
    if p >= 0.4:
        return "developing"
    return "struggling"


def expected_correct(p, slip, guess):
    """Predicted probability of answering the next item correctly."""
    p = clamp(p)
    return p * (1 - slip) + (1 - p) * guess


def target_difficulty(p_known, attempts=0):
    """Pick the next item difficulty (1-5) so that predicted success is roughly 70 to 85 percent."""
    if attempts == 0:
        return 2
    if p_known < 0.3:
        return 1
    if p_known < 0.5:
        return 2
    if p_known < 0.75:
        return 3
    if p_known < 0.9:
        return 4
    return 5
