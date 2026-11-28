from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path, re_path
from apps.core.spa import spa_index
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts.views import AdminUserViewSet
from apps.assessments import views as aviews
from apps.adaptive_learning import views as adv
from apps.notifications.views import NotificationViewSet
from apps.analytics import views as anv
from apps.subscriptions import views as sv
from apps.core.views import ContactView
from apps.ai_tutor.views import AIStatusView, ConversationViewSet
from apps.documents.views import DocumentSearchView, DocumentViewSet
from apps.courses.views import CourseViewSet, EnrollmentViewSet, SubjectViewSet, TopicPrerequisiteViewSet, TopicViewSet
from apps.knowledge_engine import views as kviews
from apps.students.views import LearningSessionViewSet, MyProfileView
from apps.teachers.views import MyTeacherProfileView
from apps.universities.views import DepartmentViewSet, UniversityViewSet

router = DefaultRouter()
router.register("subjects", SubjectViewSet, basename="subject")
router.register("topics", TopicViewSet, basename="topic")
router.register("topic-prerequisites", TopicPrerequisiteViewSet, basename="topic-prerequisite")
router.register("courses", CourseViewSet, basename="course")
router.register("enrollments", EnrollmentViewSet, basename="enrollment")
router.register("learning-sessions", LearningSessionViewSet, basename="learning-session")
router.register("admin/users", AdminUserViewSet, basename="admin-user")
router.register("tutor/conversations", ConversationViewSet, basename="tutor-conversation")
router.register("quizzes", aviews.QuizViewSet, basename="quiz")
router.register("attempts", aviews.AttemptViewSet, basename="attempt")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("admin/ai-usage", anv.AIUsageViewSet, basename="ai-usage")
router.register("admin/audit-logs", anv.AuditLogViewSet, basename="audit-log")
router.register("admin/settings", anv.SystemSettingViewSet, basename="system-setting")
router.register("admin/plans", sv.AdminPlanViewSet, basename="admin-plan")
router.register("admin/subscriptions", sv.AdminSubscriptionViewSet, basename="admin-subscription")
router.register("admin/payments", sv.AdminPaymentViewSet, basename="admin-payment")
router.register("payments", sv.MyPaymentsView, basename="payment")
router.register("documents", DocumentViewSet, basename="document")
router.register("universities", UniversityViewSet, basename="university")
router.register("departments", DepartmentViewSet, basename="department")


def health(_request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/students/me/", MyProfileView.as_view()),
    path("api/teachers/me/", MyTeacherProfileView.as_view()),
    path("api/knowledge/profile/", kviews.KnowledgeProfileView.as_view()),
    path("api/knowledge/method/", kviews.MethodView.as_view()),
    path("api/knowledge/topics/<int:topic_id>/", kviews.TopicKnowledgeView.as_view()),
    path("api/knowledge/mistakes/", kviews.MistakeListView.as_view()),
    path("api/knowledge/mistakes/<int:pk>/resolve/", kviews.MistakeResolveView.as_view()),
    path("api/answers/<int:pk>/grade/", aviews.ManualGradeView.as_view()),
    path("api/answers/pending-review/", aviews.PendingReviewView.as_view()),
    path("api/ai/analyze-mistakes/", aviews.AnalyzeMistakesView.as_view()),
    path("api/adaptive/today/", adv.TodayPlanView.as_view()),
    path("api/adaptive/recommendations/<int:pk>/status/", adv.RecommendationStatusView.as_view()),
    path("api/adaptive/revision/", adv.RevisionView.as_view()),
    path("api/adaptive/learning-path/", adv.LearningPathView.as_view()),
    path("api/adaptive/narrate/", adv.NarratePlanView.as_view()),
    path("api/analytics/student/progress/", anv.StudentProgressView.as_view()),
    path("api/analytics/student/history/", anv.StudentHistoryView.as_view()),
    path("api/analytics/courses/<int:course_id>/", anv.CourseAnalyticsView.as_view()),
    path("api/analytics/courses/<int:course_id>/students/<int:student_id>/", anv.CourseStudentView.as_view()),
    path("api/analytics/university/", anv.UniversityAnalyticsView.as_view()),
    path("api/analytics/university/report.csv", anv.UniversityReportCSV.as_view()),
    path("api/analytics/platform/", anv.PlatformAnalyticsView.as_view()),
    path("api/plans/", sv.PlanListView.as_view()),
    path("api/subscription/", sv.MySubscriptionView.as_view()),
    path("api/subscription/checkout/", sv.CheckoutView.as_view()),
    path("api/subscription/cancel/", sv.CancelView.as_view()),
    path("api/payments/<int:pk>/mock-confirm/", sv.MockConfirmView.as_view()),
    path("api/webhooks/stripe/", sv.StripeWebhookView.as_view()),
    path("api/contact/", ContactView.as_view()),
    path("api/ai/status/", AIStatusView.as_view()),
    path("api/documents/search/", DocumentSearchView.as_view()),
    path("api/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Single-service deploy: serve the built React app for every non-API path.
urlpatterns += [path("healthz/", lambda r: JsonResponse({"status": "ok"})), re_path(r"^(?!api/|admin/|static/|media/|healthz).*$", spa_index)]
