from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import Role
from apps.core.permissions import IsSuperAdmin, IsUniversityAdmin
from apps.core.utils import audit

from .models import Department, University
from .serializers import DepartmentSerializer, UniversitySerializer


def _is_super(u):
    return u.is_superuser or u.role == Role.SUPER_ADMIN


class UniversityViewSet(viewsets.ModelViewSet):
    serializer_class = UniversitySerializer
    search_fields = ["name"]

    def get_permissions(self):
        return [IsUniversityAdmin()] if self.action in ("list", "retrieve", "update", "partial_update") else [IsSuperAdmin()]

    def get_queryset(self):
        u = self.request.user
        return University.objects.all() if _is_super(u) else University.objects.filter(pk=u.university_id)

    def perform_create(self, ser):
        audit(self.request, "university.created", ser.save())


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = [IsUniversityAdmin]
    filterset_fields = ["university"]

    def get_queryset(self):
        u = self.request.user
        return Department.objects.all() if _is_super(u) else Department.objects.filter(university_id=u.university_id)

    def perform_create(self, ser):
        u = self.request.user
        if not _is_super(u):
            if not u.university_id:
                raise PermissionDenied("No university assigned.")
            ser.save(university=u.university)
        else:
            ser.save()
