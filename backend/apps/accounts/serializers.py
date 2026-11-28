from django.contrib.auth import authenticate, password_validation
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from apps.students.models import StudentProfile
from apps.teachers.models import TeacherProfile

from .models import Role, User


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "full_name", "role", "university", "department", "date_joined"]
        read_only_fields = ["id", "email", "role", "university", "department", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    """Public registration always creates a STUDENT. Staff accounts are created by admins."""
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["email", "password", "first_name", "last_name"]

    def validate_email(self, v):
        v = v.lower()
        if User.objects.filter(email__iexact=v).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return v

    def validate(self, attrs):
        password_validation.validate_password(attrs["password"], User(email=attrs["email"],
                                              first_name=attrs.get("first_name", ""), last_name=attrs.get("last_name", "")))
        return attrs

    def create(self, data):
        user = User.objects.create_user(role=Role.STUDENT, **data)
        StudentProfile.objects.create(user=user)
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(request=self.context.get("request"), email=attrs["email"].lower(), password=attrs["password"])
        if not user or not user.is_active:
            raise serializers.ValidationError("Invalid email or password.")
        attrs["user"] = user
        return attrs


def tokens_for(user):
    r = RefreshToken.for_user(user)
    return {"access": str(r.access_token), "refresh": str(r)}


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["old_password"]):
            raise serializers.ValidationError({"old_password": "Incorrect password."})
        password_validation.validate_password(attrs["new_password"], user)
        return attrs


class AdminUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "role", "university", "department", "is_active", "password", "date_joined"]
        read_only_fields = ["id", "date_joined"]

    def validate(self, attrs):
        actor = self.context["request"].user
        role = attrs.get("role", getattr(self.instance, "role", Role.STUDENT))
        if actor.role == Role.UNIVERSITY_ADMIN and not actor.is_superuser:
            if role in (Role.SUPER_ADMIN, Role.UNIVERSITY_ADMIN):
                raise serializers.ValidationError({"role": "University admins can only manage students and teachers."})
            attrs["university"] = actor.university  # forced; cannot assign elsewhere
            dept = attrs.get("department")
            if dept and dept.university_id != actor.university_id:
                raise serializers.ValidationError({"department": "Department belongs to another university."})
        if attrs.get("password"):
            password_validation.validate_password(attrs["password"])
        return attrs

    def create(self, data):
        pw = data.pop("password", None)
        if not pw:
            raise serializers.ValidationError({"password": "Required."})
        data["email"] = data["email"].lower()
        user = User.objects.create_user(password=pw, **data)
        if user.role == Role.STUDENT:
            StudentProfile.objects.get_or_create(user=user)
        elif user.role == Role.TEACHER:
            TeacherProfile.objects.get_or_create(user=user)
        return user

    def update(self, inst, data):
        pw = data.pop("password", None)
        for k, v in data.items():
            setattr(inst, k, v)
        if pw:
            inst.set_password(pw)
        inst.save()
        return inst
