from django.db.models import Q

from apps.accounts.models import Role
from apps.courses.access import can_manage_course, managed_courses_qs, visible_courses

from .models import DocumentChunk, EducationalDocument


def visible_documents(user):
    qs = EducationalDocument.objects.all()
    if user.is_superuser or user.role == Role.SUPER_ADMIN:
        return qs
    own = Q(owner=user)
    if user.role == Role.STUDENT:
        enrolled = Q(is_approved=True, course__enrollments__student=user, course__enrollments__status="active")
        return qs.filter(own | enrolled).distinct()
    return qs.filter(own | Q(course__in=managed_courses_qs(user))).distinct()


def tutor_chunk_scopes(student, course=None):
    """(course material chunks, personal chunks) the student may be answered from."""
    base = DocumentChunk.objects.filter(document__status="ready")
    course_q = Q(document__is_approved=True, document__course__enrollments__student=student,
                 document__course__enrollments__status="active")
    if course is not None:
        course_q &= Q(document__course=course)
    course_chunks = base.filter(course_q).distinct()
    personal = base.filter(document__owner=student, document__course__isnull=True)
    return course_chunks, personal
