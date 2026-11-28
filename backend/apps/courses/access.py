"""Central visibility rules for courses (data isolation)."""
from django.db.models import Q

from apps.accounts.models import Role

from .models import Course


def visible_courses(user):
    qs = Course.objects.all()
    if user.is_superuser or user.role == Role.SUPER_ADMIN:
        return qs
    if user.role == Role.UNIVERSITY_ADMIN:
        return qs.filter(university_id=user.university_id) if user.university_id else qs.none()
    if user.role == Role.TEACHER:
        q = Q(teacher=user)
        if user.university_id:
            q |= Q(university_id=user.university_id, is_published=True)
        return qs.filter(q).distinct()
    q = Q(enrollments__student=user, enrollments__status="active")
    pub = Q(is_published=True) & (Q(is_public=True) | (Q(university_id=user.university_id) if user.university_id else Q(pk__in=[])))
    return qs.filter(q | pub).distinct()


def can_manage_course(user, course):
    if user.is_superuser or user.role == Role.SUPER_ADMIN:
        return True
    if user.role == Role.UNIVERSITY_ADMIN:
        return bool(user.university_id) and course.university_id == user.university_id
    return user.role == Role.TEACHER and course.teacher_id == user.id


def managed_courses(user):
    return [c for c in visible_courses(user) if can_manage_course(user, c)] if user.role != Role.STUDENT else []


def managed_courses_qs(user):
    if user.is_superuser or user.role == Role.SUPER_ADMIN:
        return Course.objects.all()
    if user.role == Role.UNIVERSITY_ADMIN:
        return Course.objects.filter(university_id=user.university_id) if user.university_id else Course.objects.none()
    if user.role == Role.TEACHER:
        return Course.objects.filter(teacher=user)
    return Course.objects.none()
