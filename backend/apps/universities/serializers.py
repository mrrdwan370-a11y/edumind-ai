from rest_framework import serializers

from .models import Department, University


class UniversitySerializer(serializers.ModelSerializer):
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = University
        fields = ["id", "name", "slug", "email_domain", "country", "is_active", "student_count"]
        read_only_fields = ["slug"]

    def get_student_count(self, o):
        return o.members.filter(role="student").count()


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "university", "name", "code"]
