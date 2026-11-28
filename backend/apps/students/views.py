from django.utils import timezone
from rest_framework import generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.permissions import IsStudent

from .models import LearningSession, StudentProfile
from .serializers import LearningSessionSerializer, StudentProfileSerializer


class MyProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = StudentProfileSerializer
    permission_classes = [IsStudent]

    def get_object(self):
        return StudentProfile.objects.get_or_create(user=self.request.user)[0]


class LearningSessionViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = LearningSessionSerializer
    permission_classes = [IsStudent]
    filterset_fields = ["kind", "subject", "topic"]

    def get_queryset(self):
        return LearningSession.objects.filter(student=self.request.user)

    def perform_create(self, ser):
        ser.save(student=self.request.user)

    @action(detail=True, methods=["post"])
    def end(self, request, pk=None):
        s = self.get_object()
        if not s.ended_at:
            s.ended_at = timezone.now()
            # cap at 4h so an abandoned session does not inflate study time
            s.duration_seconds = min(int((s.ended_at - s.started_at).total_seconds()), 4 * 3600)
            s.save()
        return Response(LearningSessionSerializer(s).data)
