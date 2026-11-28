from django.db import transaction
from rest_framework import serializers

from .models import Answer, Question, Quiz, QuizAttempt


class StudentQuestionSerializer(serializers.ModelSerializer):
    """What a learner sees before answering: no solution fields."""
    class Meta:
        model = Question
        fields = ["id", "topic", "qtype", "prompt", "options", "difficulty", "order"]


class QuestionSerializer(serializers.ModelSerializer):
    """Full question for teachers/authors."""
    class Meta:
        model = Question
        fields = ["id", "topic", "qtype", "prompt", "options", "correct_answer", "accepted_answers", "solution_steps",
                  "explanation", "difficulty", "order"]

    def validate(self, a):
        t = a.get("qtype", getattr(self.instance, "qtype", None))
        opts = a.get("options", getattr(self.instance, "options", []))
        correct = str(a.get("correct_answer", getattr(self.instance, "correct_answer", ""))).strip()
        if not correct:
            raise serializers.ValidationError({"correct_answer": "Required."})
        if t == "mcq":
            if len(opts) < 2:
                raise serializers.ValidationError({"options": "Multiple choice needs at least 2 options."})
            if correct not in opts:
                raise serializers.ValidationError({"correct_answer": "Must match one of the options exactly."})
        elif t == "tf":
            if correct.lower() not in ("true", "false"):
                raise serializers.ValidationError({"correct_answer": "Must be 'true' or 'false'."})
            a["correct_answer"] = correct.lower()
        return a


class QuizSerializer(serializers.ModelSerializer):
    questions = QuestionSerializer(many=True, required=False)
    question_count = serializers.IntegerField(source="questions.count", read_only=True)

    class Meta:
        model = Quiz
        fields = ["id", "title", "description", "course", "subject", "topic", "source", "difficulty", "is_published",
                  "question_count", "questions", "created_at"]
        read_only_fields = ["source", "created_at"]

    def validate(self, a):
        if not a.get("course") and not (self.instance and self.instance.course_id):
            raise serializers.ValidationError({"course": "A quiz must belong to a course."})
        course = a.get("course")
        if course:
            from apps.courses.access import can_manage_course
            if not can_manage_course(self.context["request"].user, course):
                raise serializers.ValidationError({"course": "You cannot add quizzes to this course."})
        return a

    @transaction.atomic
    def create(self, data):
        qs = data.pop("questions", [])
        quiz = Quiz.objects.create(created_by=self.context["request"].user, source=Quiz.Source.TEACHER, **data)
        for i, q in enumerate(qs):
            Question.objects.create(quiz=quiz, order=q.pop("order", i), **q)
        return quiz

    @transaction.atomic
    def update(self, inst, data):
        qs = data.pop("questions", None)
        for k, v in data.items():
            setattr(inst, k, v)
        inst.save()
        if qs is not None:
            inst.questions.all().delete()
            for i, q in enumerate(qs):
                Question.objects.create(quiz=inst, order=q.pop("order", i), **q)
        return inst


class StudentQuizSerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(source="questions.count", read_only=True)
    topic_name = serializers.CharField(source="topic.name", read_only=True, default=None)

    class Meta:
        model = Quiz
        fields = ["id", "title", "description", "course", "subject", "topic", "topic_name", "source", "difficulty", "question_count"]


class AttemptSerializer(serializers.ModelSerializer):
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    questions = serializers.SerializerMethodField()

    class Meta:
        model = QuizAttempt
        fields = ["id", "quiz", "quiz_title", "status", "score", "started_at", "completed_at", "questions"]

    def get_questions(self, obj):
        if not self.context.get("with_questions"):
            return None
        return StudentQuestionSerializer(obj.quiz.questions.all(), many=True).data


class AnswerInSerializer(serializers.Serializer):
    question = serializers.PrimaryKeyRelatedField(queryset=Question.objects.all())
    response = serializers.CharField(allow_blank=True, max_length=6000)
    response_time_ms = serializers.IntegerField(required=False, min_value=0, max_value=3_600_000)
    confidence = serializers.IntegerField(required=False, min_value=1, max_value=5)


class GenerateSerializer(serializers.Serializer):
    topic = serializers.IntegerField()
    count = serializers.IntegerField(min_value=1, max_value=10, default=5)
    difficulty = serializers.IntegerField(min_value=1, max_value=5, required=False)
    types = serializers.ListField(child=serializers.ChoiceField(choices=["mcq", "tf", "short", "steps"]), required=False)
    course = serializers.IntegerField(required=False)


class ManualGradeSerializer(serializers.Serializer):
    score = serializers.FloatField(min_value=0, max_value=1)
    feedback = serializers.CharField(required=False, allow_blank=True, max_length=1000)
