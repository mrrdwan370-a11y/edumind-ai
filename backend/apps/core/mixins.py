from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import Role


class ReadAnyWriteStaff(BasePermission):
    """Any authenticated user may read; teachers and above may write."""
    def has_permission(self, request, view):
        u = request.user
        if not (u and u.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return u.role in (Role.TEACHER, Role.UNIVERSITY_ADMIN, Role.SUPER_ADMIN) or u.is_superuser


def is_staff_role(u):
    return u.role in (Role.TEACHER, Role.UNIVERSITY_ADMIN, Role.SUPER_ADMIN) or u.is_superuser
