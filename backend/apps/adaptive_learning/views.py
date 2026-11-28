from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_tutor import gateway
from apps.core.permissions import IsStudent
from apps.core.throttles import AIRateThrottle
from apps.subscriptions.services import enforce_limit, get_plan, require_feature

from . import engine
from .models import LearningRecommendation


def rec_dict(r):
    return {"id": r.id, "topic": r.topic_id, "topic_name": r.topic.name, "subject": r.topic.subject_id,
            "subject_name": r.topic.subject.name, "kind": r.kind, "reason": r.reason, "evidence": r.evidence,
            "priority": r.priority, "target_difficulty": r.target_difficulty, "status": r.status, "plan_date": r.plan_date,
            "estimated_minutes": engine.MINUTES[r.kind]}


class TodayPlanView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        basic = not get_plan(request.user).has_feature("learning_path")
        recs = engine.generate_plan(request.user, basic=basic, refresh=request.query_params.get("refresh") == "1")
        topics = engine.student_topics(request.user)
        return Response({"date": timezone.now().date(), "limited_plan": basic,
                         "items": [rec_dict(r) for r in recs],
                         "message": "" if topics else "Enroll in a course (or practice a topic) to get a personalised plan.",
                         "basis": "Computed from your measured answers and the knowledge model. AI is not used to choose items."})


class RecommendationStatusView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        st = request.data.get("status")
        if st not in ("done", "dismissed", "pending"):
            raise ValidationError({"status": "Use done, dismissed or pending."})
        n = LearningRecommendation.objects.filter(student=request.user, pk=pk).update(status=st)
        if not n:
            return Response(status=404)
        return Response({"id": pk, "status": st})


class RevisionView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        items = engine.revision_overview(request.user)
        advanced = get_plan(request.user).has_feature("advanced_revision")
        if not advanced:  # free plan: due list only, no forecast / retention estimates
            items = [{k: v for k, v in i.items() if k not in ("estimated_retention_now", "measured_recall_at_last_review", "interval_days", "lapses")}
                     for i in items if i["is_due"]]
        return Response({"advanced": advanced, "due_count": sum(1 for i in items if i["is_due"]), "items": items})


class LearningPathView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        require_feature(request.user, "learning_path")
        return Response({"path": engine.learning_path(request.user, request.query_params.get("subject"))})


class NarratePlanView(APIView):
    """Optional AI wording of the computed plan. The plan itself is never AI-generated."""
    permission_classes = [IsStudent]
    throttle_classes = [AIRateThrottle]

    def post(self, request):
        gateway.require_configured()
        enforce_limit(request.user, "ai_messages")
        recs = engine.generate_plan(request.user, basic=not get_plan(request.user).has_feature("learning_path"))
        if not recs:
            return Response({"narrative": "", "detail": "No plan items yet."})
        lines = "\n".join(f"- {r.kind}: {r.topic.name} ({r.reason})" for r in recs)
        res = gateway.chat(request.user, "tutor", [{"role": "user", "content": f"Today's computed study plan:\n{lines}"}],
                           system="You are a study coach. In 3 to 5 short sentences, explain this plan to the student and why the order makes sense. "
                                  "Use only the facts given. Do not add topics or numbers.", temperature=0.4, max_tokens=400)
        return Response({"narrative": res.text})
