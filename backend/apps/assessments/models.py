from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStamped


class Quiz(TimeStamped):
    class Source(models.TextChoices):
        TEACHER = "teacher", "Teacher-authored"
        AI = "ai", "AI-generated"
        ADAPTIVE = "adaptive", "Adaptive (system-selected)"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    course = models.ForeignKey("courses.Course", null=True, blank=True, on_delete=models.CASCADE, related_name="quizzes")
    subject = models.ForeignKey("courses.Subject", null=True, blank=True, on_delete=models.SET_NULL, related_name="quizzes")
    topic = models.ForeignKey("courses.Topic", null=True, blank=True, on_delete=models.SET_NULL, related_name="quizzes")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="created_quizzes")
    # Set for personal (generated/adaptive) quizzes: only this student can see/take it.
    owner_student = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                                      related_name="personal_quizzes")
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.TEACHER)
    difficulty = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1), MaxValueValidator(5)])
    is_published = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "quizzes"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["course", "is_published"]), models.Index(fields=["owner_student"])]

    def __str__(self):
        return self.title


class Question(TimeStamped):
    class Type(models.TextChoices):
        MCQ = "mcq", "Multiple choice"
        TRUE_FALSE = "tf", "True/False"
        SHORT = "short", "Short answer"
        STEPS = "steps", "Step-by-step problem"

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    topic = models.ForeignKey("courses.Topic", null=True, blank=True, on_delete=models.SET_NULL, related_name="questions")
    qtype = models.CharField(max_length=6, choices=Type.choices)
    prompt = models.TextField()
    options = models.JSONField(default=list, blank=True)           # MCQ choices
    correct_answer = models.TextField()                            # option text / "true"|"false" / reference answer
    accepted_answers = models.JSONField(default=list, blank=True)  # alternates for short answers
    solution_steps = models.JSONField(default=list, blank=True)    # reference steps for STEPS questions
    explanation = models.TextField(blank=True)
    difficulty = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1), MaxValueValidator(5)])
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["quiz", "order", "id"]
        constraints = [models.CheckConstraint(check=Q(difficulty__gte=1, difficulty__lte=5), name="question_difficulty_1_5")]
        indexes = [models.Index(fields=["topic", "difficulty"])]


class QuizAttempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quiz_attempts")
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.IN_PROGRESS)
    score = models.FloatField(null=True, blank=True)  # 0..1
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["student", "-started_at"])]


class Answer(models.Model):
    class Grader(models.TextChoices):
        EXACT = "exact", "Deterministic match"
        AI = "ai", "AI evaluation"
        PENDING = "pending", "Needs review"

    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="answers")
    response = models.TextField(blank=True)
    score = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(1)])
    is_correct = models.BooleanField(null=True)
    graded_by = models.CharField(max_length=8, choices=Grader.choices, default=Grader.EXACT)
    feedback = models.TextField(blank=True)
    response_time_ms = models.PositiveIntegerField(null=True, blank=True)
    confidence = models.PositiveSmallIntegerField(null=True, blank=True,
                                                  validators=[MinValueValidator(1), MaxValueValidator(5)])
    answered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["attempt", "question"], name="uniq_answer_per_question")]
