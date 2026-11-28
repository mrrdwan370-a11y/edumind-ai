from rest_framework import serializers

from .models import LearningSession, StudentProfile


class StudentProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentProfile
        fields = ["grade_level", "goals", "preferred_style", "daily_goal_minutes", "timezone", "onboarding_complete"]

    def validate_daily_goal_minutes(self, v):
        if not 5 <= v <= 600:
            raise serializers.ValidationError("Must be between 5 and 600.")
        return v

    def validate_timezone(self, v):
        import zoneinfo
        try:
            zoneinfo.ZoneInfo(v)
        except Exception:
            raise serializers.ValidationError("Unknown timezone.")
        return v


class LearningSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningSession
        fields = ["id", "kind", "subject", "topic", "started_at", "ended_at", "duration_seconds"]
        read_only_fields = ["started_at", "ended_at", "duration_seconds"]
