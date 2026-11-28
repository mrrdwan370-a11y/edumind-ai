import os

from django.core.files.storage import default_storage
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.core.utils import audit
from apps.courses.access import can_manage_course
from apps.courses.models import Course
from apps.subscriptions.services import get_plan

from .access import tutor_chunk_scopes, visible_documents
from .models import EducationalDocument
from .processing import process_document, search_chunks, validate_upload
from .serializers import ChunkSerializer, DocumentSerializer
from .tasks import process_document_task


class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filterset_fields = ["course", "subject", "status", "is_approved"]
    search_fields = ["title"]

    def get_queryset(self):
        return visible_documents(self.request.user).select_related("owner")

    def create(self, request, *a, **kw):
        user = request.user
        f = request.FILES.get("file")
        if not f:
            raise ValidationError({"file": "No file uploaded."})
        ftype = validate_upload(f)
        limit = get_plan(user).documents_max
        if limit >= 0 and EducationalDocument.objects.filter(owner=user).count() >= limit:
            raise ValidationError({"detail": f"Document limit of your plan reached ({limit})."})
        course = None
        if request.data.get("course"):
            course = Course.objects.filter(pk=request.data["course"]).first()
            if not course:
                raise ValidationError({"course": "Unknown course."})
            if user.role == Role.STUDENT or not can_manage_course(user, course):
                raise PermissionDenied("Only the course teacher or an admin can attach materials to a course.")
        title = (request.data.get("title") or os.path.splitext(f.name)[0])[:255]
        doc = EducationalDocument.objects.create(
            owner=user, course=course, title=title, file=f, file_type=ftype, size_bytes=f.size,
            subject_id=request.data.get("subject") or None,
            is_approved=bool(course and user.role != Role.STUDENT), approved_by=user if course else None)
        audit(request, "document.uploaded", doc, type=ftype, size=f.size)
        process_document_task.delay(doc.id)
        doc.refresh_from_db()
        return Response(DocumentSerializer(doc).data, status=status.HTTP_201_CREATED)

    def update(self, request, *a, **kw):
        doc = self.get_object()
        if doc.owner_id != request.user.id and not (doc.course and can_manage_course(request.user, doc.course)):
            raise PermissionDenied()
        allowed = {}
        if "title" in request.data:
            allowed["title"] = request.data["title"]
        if "is_approved" in request.data and doc.course and can_manage_course(request.user, doc.course):
            allowed["is_approved"] = str(request.data["is_approved"]).lower() in ("1", "true")
            allowed["approved_by"] = request.user
        for k, v in allowed.items():
            setattr(doc, k, v)
        doc.save()
        audit(request, "document.updated", doc, fields=list(allowed))
        return Response(DocumentSerializer(doc).data)

    partial_update = update

    def destroy(self, request, *a, **kw):
        doc = self.get_object()
        if not (doc.owner_id == request.user.id or request.user.role == Role.SUPER_ADMIN
                or (doc.course and can_manage_course(request.user, doc.course))):
            raise PermissionDenied()
        audit(request, "document.deleted", doc)
        doc.file.delete(save=False)
        doc.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"])
    def chunks(self, request, pk=None):
        return Response(ChunkSerializer(self.get_object().chunks.all()[:500], many=True).data)

    @action(detail=True, methods=["post"])
    def reprocess(self, request, pk=None):
        doc = self.get_object()
        if doc.owner_id != request.user.id and not (doc.course and can_manage_course(request.user, doc.course)):
            raise PermissionDenied()
        process_document_task.delay(doc.id)
        doc.refresh_from_db()
        return Response(DocumentSerializer(doc).data)


class DocumentSearchView(APIView):
    """Search the documents the user may see. POST {query, course?}."""

    def post(self, request):
        q = (request.data.get("query") or "").strip()
        if len(q) < 2:
            raise ValidationError({"query": "Enter at least 2 characters."})
        from .models import DocumentChunk
        qs = DocumentChunk.objects.filter(document__in=visible_documents(request.user), document__status="ready")
        if request.data.get("course"):
            qs = qs.filter(document__course_id=request.data["course"])
        results, method = search_chunks(request.user, q, qs, k=8)
        return Response({"method": method, "results": [
            {"score": round(s, 4), "document": c.document_id, "title": c.document.title, "chunk": c.index,
             "page": c.page, "snippet": c.content[:400]} for s, c in results]})
