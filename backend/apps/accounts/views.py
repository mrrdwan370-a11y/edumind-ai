import secrets

from rest_framework.decorators import action
from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.core.permissions import IsUniversityAdmin
from apps.core.throttles import AuthRateThrottle
from apps.core.utils import audit

from .models import Role, User
from .serializers import (AdminUserSerializer, ChangePasswordSerializer, LoginSerializer, RegisterSerializer,
                          UserSerializer, tokens_for)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AuthRateThrottle]

    def create(self, request, *a, **kw):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        audit(request, "auth.register", user, user=user)
        return Response({"user": UserSerializer(user).data, **tokens_for(user)}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AuthRateThrottle]
    serializer_class = LoginSerializer

    def post(self, request):
        ser = LoginSerializer(data=request.data, context={"request": request})
        if not ser.is_valid():
            audit(request, "auth.login_failed", email=str(request.data.get("email", ""))[:120])
            return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)
        user = ser.validated_data["user"]
        audit(request, "auth.login", user, user=user)
        return Response({"user": UserSerializer(user).data, **tokens_for(user)})


class LogoutView(APIView):
    def post(self, request):
        try:
            RefreshToken(request.data.get("refresh", "")).blacklist()
        except TokenError:
            return Response({"detail": "Invalid refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        audit(request, "auth.logout")
        return Response(status=status.HTTP_204_NO_CONTENT)


class RefreshView(TokenRefreshView):
    throttle_classes = [AuthRateThrottle]


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    def post(self, request):
        ser = ChangePasswordSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        request.user.set_password(ser.validated_data["new_password"])
        request.user.save()
        audit(request, "auth.password_changed")
        return Response({"detail": "Password updated."})


class AdminUserViewSet(viewsets.ModelViewSet):
    """Super admin: all users. University admin: users of own university (students/teachers only)."""
    serializer_class = AdminUserSerializer
    permission_classes = [IsUniversityAdmin]
    filterset_fields = ["role", "is_active", "university", "department"]
    search_fields = ["email", "first_name", "last_name"]

    def get_queryset(self):
        qs = User.objects.all().order_by("-date_joined")
        u = self.request.user
        if u.role == Role.SUPER_ADMIN or u.is_superuser:
            return qs
        return qs.filter(university=u.university, role__in=[Role.STUDENT, Role.TEACHER]) if u.university_id else qs.none()

    def perform_create(self, ser):
        obj = ser.save()
        audit(self.request, "admin.user_created", obj, role=obj.role)

    def perform_update(self, ser):
        obj = ser.save()
        audit(self.request, "admin.user_updated", obj)

    def perform_destroy(self, obj):
        audit(self.request, "admin.user_deactivated", obj)
        obj.is_active = False  # soft delete keeps learning history
        obj.save(update_fields=["is_active"])


    @action(detail=False, methods=["post"])
    def bulk(self, request):
        """Bulk create students/teachers: {"users": [{"email","first_name","last_name","role","department"}]}.
        Returns one-time temporary passwords; the admin must pass them on securely."""
        from apps.subscriptions.services import require_feature
        from rest_framework.exceptions import ValidationError
        actor = request.user
        if actor.role != Role.SUPER_ADMIN and not actor.is_superuser:
            require_feature(actor, "bulk_students")
        rows = request.data.get("users")
        if not isinstance(rows, list) or not rows or len(rows) > 500:
            raise ValidationError({"users": "Provide between 1 and 500 users."})
        created, errors = [], []
        for i, row in enumerate(rows):
            temp = secrets.token_urlsafe(9)
            ser = AdminUserSerializer(data={**{k: row.get(k) for k in ("email", "first_name", "last_name", "role", "department") if row.get(k) is not None},
                                            "role": row.get("role", "student"), "password": temp}, context={"request": request})
            if ser.is_valid():
                u = ser.save()
                created.append({"email": u.email, "role": u.role, "temporary_password": temp})
            else:
                errors.append({"row": i, "email": row.get("email"), "errors": ser.errors})
        audit(request, "admin.bulk_users", created=len(created), failed=len(errors))
        return Response({"created": created, "errors": errors}, status=status.HTTP_201_CREATED if created else 400)
