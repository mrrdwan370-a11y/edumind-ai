from rest_framework import serializers

from .models import DocumentChunk, EducationalDocument


class DocumentSerializer(serializers.ModelSerializer):
    chunk_count = serializers.IntegerField(source="chunks.count", read_only=True)
    owner_email = serializers.CharField(source="owner.email", read_only=True)

    class Meta:
        model = EducationalDocument
        fields = ["id", "title", "course", "subject", "file_type", "size_bytes", "status", "error", "embedded",
                  "is_approved", "chunk_count", "owner_email", "created_at"]
        read_only_fields = ["file_type", "size_bytes", "status", "error", "embedded", "is_approved", "created_at"]


class ChunkSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentChunk
        fields = ["id", "index", "page", "content"]
