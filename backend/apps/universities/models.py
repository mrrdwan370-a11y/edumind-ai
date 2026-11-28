from django.db import models
from django.utils.text import slugify

from apps.core.models import TimeStamped


class University(TimeStamped):
    name = models.CharField(max_length=200, unique=True)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    email_domain = models.CharField(max_length=120, blank=True)
    country = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "universities"
        ordering = ["name"]

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*a, **kw)

    def __str__(self):
        return self.name


class Department(TimeStamped):
    university = models.ForeignKey(University, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["university__name", "name"]
        constraints = [models.UniqueConstraint(fields=["university", "name"], name="uniq_dept_name_per_univ")]

    def __str__(self):
        return f"{self.name} ({self.university})"
