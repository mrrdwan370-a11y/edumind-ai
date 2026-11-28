from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.core.mixins import ReadAnyWriteStaff, is_staff_role
from apps.core.utils import audit

from .access import can_manage_course, managed_courses_qs, visible_courses
from .models import Course, Enrollment, Subject, Topic, TopicPrerequisite
from .serializers import (CourseSerializer, EnrollmentSerializer, SubjectDetailSerializer, SubjectSerializer,
                          TopicPrerequisiteSerializer, TopicSerializer)


class SubjectViewSet(viewsets.ModelViewSet):
    queryset = Subject.objects.all().prefetch_related("topics")
    permission_classes = [ReadAnyWriteStaff]
    search_fields = ["name"]
    filterset_fields = ["department"]

    def get_serializer_class(self):
        return SubjectDetailSerializer if self.action == "retrieve" else SubjectSerializer


class TopicViewSet(viewsets.ModelViewSet):
    queryset = Topic.objects.select_related("subject").prefetch_related("prerequisite_links")
    serializer_class = TopicSerializer
    permission_classes = [ReadAnyWriteStaff]
    filterset_fields = ["subject"]
    search_fields = ["name", "description"]


class TopicPrerequisiteViewSet(mixins.CreateModelMixin, mixins.DestroyModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = TopicPrerequisite.objects.all()
    serializer_class = TopicPrerequisiteSerializer
    permission_classes = [ReadAnyWriteStaff]
    filterset_fields = ["topic", "prerequisite"]


class CourseViewSet(viewsets.ModelViewSet):
    serializer_class = CourseSerializer
    search_fields = ["title", "code", "description"]
    filterset_fields = ["is_published", "department"]

    def get_queryset(self):
        return visible_courses(self.request.user).select_related("teacher").prefetch_related("subjects").order_by("title")

    def get_permissions(self):
        return [ReadAnyWriteStaff()] if self.action not in ("enroll", "unenroll") else [IsAuthenticated()]

    def perform_create(self, ser):
        u = self.request.user
        teacher = u if u.role == Role.TEACHER else None
        obj = ser.save(teacher=teacher, university=u.university)
        audit(self.request, "course.created", obj)

    def _guard(self, obj):
        if not can_manage_course(self.request.user, obj):
            raise PermissionDenied("You cannot modify this course.")

    def perform_update(self, ser):
        self._guard(ser.instance)
        ser.save()

    def perform_destroy(self, obj):
        self._guard(obj)
        audit(self.request, "course.deleted", obj)
        obj.delete()

    @action(detail=True, methods=["post"])
    def enroll(self, request, pk=None):
        course = self.get_object()
        if request.user.role != Role.STUDENT:
            raise PermissionDenied("Only students can enroll.")
        if not course.is_published:
            raise ValidationError("Course is not open for enrollment.")
        enr, created = Enrollment.objects.get_or_create(student=request.user, course=course)
        if not created and enr.status != Enrollment.Status.ACTIVE:
            enr.status = Enrollment.Status.ACTIVE
            enr.save()
        return Response(EnrollmentSerializer(enr).data, status=status.HTTP_201_CREATED if created else 200)

    @action(detail=True, methods=["post"])
    def unenroll(self, request, pk=None):
        course = self.get_object()
        Enrollment.objects.filter(student=request.user, course=course).update(status=Enrollment.Status.DROPPED)
        return Response({"detail": "Unenrolled."})

    @action(detail=True, methods=["get"])
    def topics(self, request, pk=None):
        course = self.get_object()
        qs = Topic.objects.filter(subject__in=course.subjects.all()).select_related("subject").prefetch_related("prerequisite_links")
        return Response(TopicSerializer(qs, many=True).data)


class EnrollmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    serializer_class = EnrollmentSerializer
    filterset_fields = ["course", "status"]

    def get_queryset(self):
        u = self.request.user
        qs = Enrollment.objects.select_related("course", "student")
        if u.role == Role.STUDENT:
            return qs.filter(student=u)
        return qs.filter(course__in=managed_courses_qs(u))

    def perform_destroy(self, obj):
        if self.request.user.role == Role.STUDENT:
            raise PermissionDenied("Use the unenroll action.")
        obj.delete()
