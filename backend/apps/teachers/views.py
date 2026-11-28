from rest_framework import generics

from apps.core.permissions import IsTeacher

from .models import TeacherProfile
from .serializers import TeacherProfileSerializer


class MyTeacherProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = TeacherProfileSerializer
    permission_classes = [IsTeacher]

    def get_object(self):
        return TeacherProfile.objects.get_or_create(user=self.request.user)[0]
