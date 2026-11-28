import csv

from django.db.models import Avg, Count, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.ai_tutor.models import AIUsageLog
from apps.ai_tutor.serializers import UsageLogSerializer
from apps.core.models import AuditLog, SystemSetting
from apps.core.permissions import IsStudent, IsSuperAdmin, IsTeacherOrAbove, IsUniversityAdmin
from apps.courses.access import can_manage_course
from apps.courses.models import Course, Enrollment
from apps.subscriptions.models import Payment, Subscription
from apps.subscriptions.services import FeatureLocked, get_plan, require_feature
from apps.universities.models import Department, University

from . import services


class StudentProgressView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        return Response(services.progress(request.user, get_plan(request.user).has_feature("advanced_analytics")))


class StudentHistoryView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        return Response(services.history(request.user))


class CourseAnalyticsView(APIView):
    permission_classes = [IsTeacherOrAbove]

    def get(self, request, course_id):
        course = Course.objects.filter(pk=course_id).first()
        if not course or not can_manage_course(request.user, course):
            raise NotFound()
        return Response(services.course_analytics(course))


class CourseStudentView(APIView):
    """A teacher's view of one enrolled student's record in their course."""
    permission_classes = [IsTeacherOrAbove]

    def get(self, request, course_id, student_id):
        course = Course.objects.filter(pk=course_id).first()
        if not course or not can_manage_course(request.user, course) or \
                not Enrollment.objects.filter(course=course, student_id=student_id).exists():
            raise NotFound()
        student = User.objects.get(pk=student_id)
        data = services.progress(student, advanced=True)
        data["student"] = {"id": student.id, "email": student.email, "name": student.full_name}
        return Response(data)


def _scope_university(user):
    if user.role == Role.SUPER_ADMIN or user.is_superuser:
        return None
    return user.university


class UniversityAnalyticsView(APIView):
    permission_classes = [IsUniversityAdmin]

    def get(self, request):
        uni = _scope_university(request.user)
        if request.user.role != Role.SUPER_ADMIN and not request.user.is_superuser:
            require_feature(request.user, "university_dashboard")
        users = User.objects.filter(university=uni) if uni else User.objects.all()
        courses = Course.objects.filter(university=uni) if uni else Course.objects.all()
        students = users.filter(role=Role.STUDENT)
        from apps.assessments.models import Answer
        ans = Answer.objects.filter(attempt__student__in=students, score__isnull=False)
        week_ago = timezone.now() - timezone.timedelta(days=7)
        active = ans.filter(answered_at__gte=week_ago).values("attempt__student").distinct().count()
        depts = []
        for d in (Department.objects.filter(university=uni) if uni else Department.objects.all()).select_related("university"):
            dstu = students.filter(department=d)
            dans = Answer.objects.filter(attempt__student__in=dstu, score__isnull=False)
            n = dans.count()
            depts.append({"department": d.id, "name": d.name, "students": dstu.count(), "teachers": users.filter(role=Role.TEACHER, department=d).count(),
                          "courses": courses.filter(department=d).count(), "answers": n,
                          "accuracy": round(dans.filter(score__gte=0.7).count() / n, 3) if n else None})
        n = ans.count()
        return Response({
            "university": uni.name if uni else "All universities",
            "totals": {"students": students.count(), "teachers": users.filter(role=Role.TEACHER).count(), "courses": courses.count(),
                       "published_courses": courses.filter(is_published=True).count(),
                       "enrollments": Enrollment.objects.filter(course__in=courses, status="active").count(),
                       "answers_graded": n, "accuracy": round(ans.filter(score__gte=0.7).count() / n, 3) if n else None,
                       "students_active_7d": active},
            "departments": depts,
            "courses": [{"id": c.id, "title": c.title, "teacher": c.teacher.full_name if c.teacher else None, "enrolled": c.enrollments.filter(status="active").count()}
                        for c in courses.select_related("teacher")[:100]]})


class UniversityReportCSV(APIView):
    permission_classes = [IsUniversityAdmin]

    def get(self, request):
        uni = _scope_university(request.user)
        if uni is not None:
            require_feature(request.user, "institutional_reports")
        courses = Course.objects.filter(university=uni) if uni else Course.objects.all()
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="edumind-report.csv"'
        w = csv.writer(resp)
        w.writerow(["course", "teacher", "student_email", "answers", "accuracy", "mean_estimated_mastery", "at_risk"])
        for c in courses.select_related("teacher"):
            for s in services.course_analytics(c)["students"]:
                w.writerow([_csv(c.title), _csv(c.teacher.email if c.teacher else ""), _csv(s["email"]), s["answers"],
                            s["accuracy"] if s["accuracy"] is not None else "", s["mean_mastery"] if s["mean_mastery"] is not None else "", s["at_risk"]])
        return resp


def _csv(v):
    """Neutralise spreadsheet formula injection."""
    v = str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@") else v


class PlatformAnalyticsView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        now = timezone.now()
        month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        usage = AIUsageLog.objects.filter(created_at__gte=month)
        paid = Payment.objects.filter(status="succeeded")
        return Response({
            "users": {"total": User.objects.count(), "by_role": {r: User.objects.filter(role=r).count() for r, _ in Role.choices},
                      "new_7d": User.objects.filter(date_joined__gte=now - timezone.timedelta(days=7)).count()},
            "universities": University.objects.count(), "courses": Course.objects.count(),
            "subscriptions": {"by_plan": list(Subscription.objects.filter(status="active").values("plan__code").annotate(n=Count("id")))},
            "revenue_cents_total": paid.aggregate(s=Sum("amount_cents"))["s"] or 0,
            "ai_usage_this_month": {"calls": usage.count(), "failed": usage.filter(success=False).count(),
                                    "prompt_tokens": usage.aggregate(s=Sum("prompt_tokens"))["s"] or 0,
                                    "completion_tokens": usage.aggregate(s=Sum("completion_tokens"))["s"] or 0,
                                    "avg_latency_ms": round(usage.aggregate(a=Avg("latency_ms"))["a"] or 0),
                                    "by_feature": list(usage.values("feature").annotate(calls=Count("id")).order_by("-calls"))}})


class AIUsageViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = AIUsageLog.objects.select_related("user")
    serializer_class = UsageLogSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["feature", "provider", "success"]


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", default=None, read_only=True)

    class Meta:
        model = AuditLog
        fields = ["id", "user_email", "action", "target_type", "target_id", "metadata", "ip_address", "created_at"]


class AuditLogViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = AuditLog.objects.select_related("user")
    serializer_class = AuditLogSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["action", "target_type"]
    search_fields = ["action", "user__email"]


class SystemSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemSetting
        fields = ["id", "key", "value", "description", "updated_at"]


class SystemSettingViewSet(viewsets.ModelViewSet):
    queryset = SystemSetting.objects.all()
    serializer_class = SystemSettingSerializer
    permission_classes = [IsSuperAdmin]

    def perform_create(self, ser):
        from apps.core.utils import audit
        audit(self.request, "setting.created", ser.save())

    def perform_update(self, ser):
        from apps.core.utils import audit
        audit(self.request, "setting.updated", ser.save())
