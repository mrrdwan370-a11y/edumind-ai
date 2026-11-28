from rest_framework.permissions import BasePermission

from apps.accounts.models import Role


class HasRole(BasePermission):
    roles: tuple = ()

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and (u.role in self.roles or u.is_superuser))


class IsStudent(HasRole):
    roles = (Role.STUDENT,)


class IsTeacher(HasRole):
    roles = (Role.TEACHER,)


class IsTeacherOrAbove(HasRole):
    roles = (Role.TEACHER, Role.UNIVERSITY_ADMIN, Role.SUPER_ADMIN)


class IsUniversityAdmin(HasRole):
    roles = (Role.UNIVERSITY_ADMIN, Role.SUPER_ADMIN)


class IsSuperAdmin(HasRole):
    roles = (Role.SUPER_ADMIN,)
