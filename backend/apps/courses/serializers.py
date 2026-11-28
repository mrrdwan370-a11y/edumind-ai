from rest_framework import serializers

from .models import Course, Enrollment, Subject, Topic, TopicPrerequisite


class TopicSerializer(serializers.ModelSerializer):
    prerequisite_ids = serializers.SerializerMethodField()
    subject_name = serializers.CharField(source="subject.name", read_only=True)

    class Meta:
        model = Topic
        validators = []
        fields = ["id", "subject", "subject_name", "name", "description", "order", "difficulty", "prerequisite_ids"]

    def get_prerequisite_ids(self, obj):
        return [l.prerequisite_id for l in obj.prerequisite_links.all()]

    def validate(self, attrs):
        subject = attrs.get("subject", getattr(self.instance, "subject", None))
        name = attrs.get("name", getattr(self.instance, "name", None))
        qs = Topic.objects.filter(subject=subject, name__iexact=name)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError({"name": "This subject already has a topic with that name."})
        return attrs


class SubjectSerializer(serializers.ModelSerializer):
    topic_count = serializers.IntegerField(source="topics.count", read_only=True)

    class Meta:
        model = Subject
        fields = ["id", "name", "slug", "description", "department", "topic_count"]
        read_only_fields = ["slug"]
        validators = []  # uniqueness checked below (conditional DB constraints)

    def validate(self, attrs):
        name = attrs.get("name", getattr(self.instance, "name", None))
        dept = attrs.get("department", getattr(self.instance, "department", None))
        qs = Subject.objects.filter(name__iexact=name, department=dept)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError({"name": "A subject with this name already exists."})
        return attrs


class SubjectDetailSerializer(SubjectSerializer):
    topics = TopicSerializer(many=True, read_only=True)

    class Meta(SubjectSerializer.Meta):
        fields = SubjectSerializer.Meta.fields + ["topics"]


class TopicPrerequisiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = TopicPrerequisite
        validators = []
        fields = ["id", "topic", "prerequisite"]

    def validate(self, attrs):
        if attrs["topic"] == attrs["prerequisite"]:
            raise serializers.ValidationError("A topic cannot be its own prerequisite.")
        if TopicPrerequisite.objects.filter(**attrs).exists():
            raise serializers.ValidationError("Prerequisite already exists.")
        tmp = TopicPrerequisite(**attrs)
        from django.core.exceptions import ValidationError as DjVE
        try:
            tmp.clean()
        except DjVE as e:
            raise serializers.ValidationError(e.messages)
        return attrs


class CourseSerializer(serializers.ModelSerializer):
    teacher_name = serializers.CharField(source="teacher.full_name", read_only=True)
    enrolled = serializers.SerializerMethodField()
    student_count = serializers.IntegerField(source="enrollments.count", read_only=True)
    teacher_id = serializers.PrimaryKeyRelatedField(source="teacher", queryset=__import__("apps.accounts.models", fromlist=["User"]).User.objects.all(), required=False, allow_null=True)
    subject_ids = serializers.PrimaryKeyRelatedField(source="subjects", many=True, queryset=Subject.objects.all(), required=False)

    class Meta:
        model = Course
        fields = ["id", "title", "code", "description", "teacher", "teacher_id", "teacher_name", "university", "department",
                  "subject_ids", "is_published", "is_public", "enrolled", "student_count", "created_at"]
        read_only_fields = ["teacher", "university", "created_at"]

    def get_enrolled(self, obj):
        u = self.context["request"].user
        return obj.enrollments.filter(student=u, status="active").exists()

    def validate_teacher_id(self, t):
        u = self.context["request"].user
        if t is not None and (t.role != "teacher" or (u.role != "super_admin" and not u.is_superuser and t.university_id != u.university_id)):
            raise serializers.ValidationError("Choose a teacher from your university.")
        if u.role == "teacher":
            raise serializers.ValidationError("Only admins can reassign a course.")
        return t

    def validate_department(self, dept):
        u = self.context["request"].user
        if dept and not u.is_superuser and u.role != "super_admin" and dept.university_id != u.university_id:
            raise serializers.ValidationError("Department belongs to another university.")
        return dept


class EnrollmentSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    student_email = serializers.CharField(source="student.email", read_only=True)

    class Meta:
        model = Enrollment
        fields = ["id", "student", "student_email", "course", "course_title", "status", "created_at"]
        read_only_fields = ["student", "created_at"]
