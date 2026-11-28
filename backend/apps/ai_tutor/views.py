from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsStudent
from apps.core.throttles import AIRateThrottle
from apps.core.utils import audit
from apps.courses.access import visible_courses
from apps.subscriptions.services import enforce_limit, usage_summary

from . import tutor
from .models import AIConversation
from .providers import ai_status
from .serializers import ConversationDetailSerializer, ConversationSerializer, MessageInSerializer


class AIStatusView(APIView):
    def get(self, request):
        return Response({**ai_status(), "usage": usage_summary(request.user)})


class ConversationViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                          mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStudent]

    def get_queryset(self):
        return AIConversation.objects.filter(student=self.request.user).prefetch_related("messages")

    def get_serializer_class(self):
        return ConversationDetailSerializer if self.action == "retrieve" else ConversationSerializer

    def perform_create(self, ser):
        course = ser.validated_data.get("course")
        if course and not visible_courses(self.request.user).filter(pk=course.pk).exists():
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"course": "Course not available."})
        ser.save(student=self.request.user)

    @action(detail=True, methods=["post"], throttle_classes=[AIRateThrottle])
    def messages(self, request, pk=None):
        conv = self.get_object()
        data = MessageInSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        enforce_limit(request.user, "ai_messages")
        msg = tutor.reply(request.user, conv, data.validated_data["content"])
        if conv.title == "New conversation":
            conv.title = data.validated_data["content"][:60]
        conv.save()  # bump updated_at
        from .serializers import AIMessageSerializer
        return Response(AIMessageSerializer(msg).data, status=status.HTTP_201_CREATED)
