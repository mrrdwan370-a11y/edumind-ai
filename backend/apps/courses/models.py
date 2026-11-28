from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.text import slugify

from apps.core.models import TimeStamped


class Subject(TimeStamped):
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, blank=True)
    description = models.TextField(blank=True)
    department = models.ForeignKey("universities.Department", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="subjects")

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["name", "department"], condition=Q(department__isnull=False),
                                               name="uniq_subject_per_dept"),
                       models.UniqueConstraint(fields=["name"], condition=Q(department__isnull=True),
                                               name="uniq_global_subject_name")]

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*a, **kw)

    def __str__(self):
        return self.name


class Topic(TimeStamped):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="topics")
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    difficulty = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1), MaxValueValidator(5)])
    prerequisites = models.ManyToManyField("self", through="TopicPrerequisite", symmetrical=False,
                                           related_name="unlocks", through_fields=("topic", "prerequisite"))

    class Meta:
        ordering = ["subject", "order", "name"]
        constraints = [models.UniqueConstraint(fields=["subject", "name"], name="uniq_topic_per_subject"),
                       models.CheckConstraint(check=Q(difficulty__gte=1, difficulty__lte=5), name="topic_difficulty_1_5")]

    def __str__(self):
        return f"{self.subject.name}: {self.name}"


class TopicPrerequisite(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="prerequisite_links")
    prerequisite = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="dependent_links")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["topic", "prerequisite"], name="uniq_topic_prereq"),
                       models.CheckConstraint(check=~Q(topic=F("prerequisite")), name="topic_not_own_prereq")]

    def clean(self):
        # Reject cycles: prerequisite must not (transitively) depend on topic.
        seen, stack = set(), [self.prerequisite_id]
        while stack:
            t = stack.pop()
            if t == self.topic_id:
                raise ValidationError("Prerequisite cycle detected.")
            if t in seen:
                continue
            seen.add(t)
            stack.extend(TopicPrerequisite.objects.filter(topic_id=t).values_list("prerequisite_id", flat=True))

    def save(self, *a, **kw):
        self.clean()
        super().save(*a, **kw)


class Course(TimeStamped):
    title = models.CharField(max_length=200)
    code = models.CharField(max_length=30, blank=True)
    description = models.TextField(blank=True)
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="taught_courses")
    university = models.ForeignKey("universities.University", null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="courses")
    department = models.ForeignKey("universities.Department", null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="courses")
    subjects = models.ManyToManyField(Subject, related_name="courses", blank=True)
    is_published = models.BooleanField(default=False)
    is_public = models.BooleanField(default=False, help_text="Visible to every student for self-enrolment")

    class Meta:
        ordering = ["title"]
        indexes = [models.Index(fields=["is_published", "is_public"])]

    def __str__(self):
        return self.title


class Enrollment(TimeStamped):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        DROPPED = "dropped", "Dropped"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["student", "course"], name="uniq_enrollment")]
        indexes = [models.Index(fields=["student", "status"])]

    def __str__(self):
        return f"{self.student_id}->{self.course_id}"
