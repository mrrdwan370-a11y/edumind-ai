from django.conf import settings
from django.db import models

from apps.core.models import TimeStamped


def upload_path(instance, filename):
    return f"documents/{instance.owner_id}/{filename}"


class EducationalDocument(TimeStamped):
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    course = models.ForeignKey("courses.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="documents")
    subject = models.ForeignKey("courses.Subject", null=True, blank=True, on_delete=models.SET_NULL, related_name="documents")
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to=upload_path)
    file_type = models.CharField(max_length=8)
    size_bytes = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.UPLOADED)
    error = models.CharField(max_length=300, blank=True)
    embedded = models.BooleanField(default=False)  # True only if embeddings were really generated
    # "Approved course material" gets priority in tutor retrieval. Teacher uploads to own course are auto-approved.
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="approved_documents")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["course", "is_approved"])]


class DocumentChunk(models.Model):
    document = models.ForeignKey(EducationalDocument, on_delete=models.CASCADE, related_name="chunks")
    index = models.PositiveIntegerField()
    content = models.TextField()
    page = models.PositiveIntegerField(null=True, blank=True)
    embedding = models.JSONField(null=True, blank=True)  # list[float]; portable fallback store (pgvector-ready)

    class Meta:
        ordering = ["document", "index"]
        constraints = [models.UniqueConstraint(fields=["document", "index"], name="uniq_chunk_index")]
