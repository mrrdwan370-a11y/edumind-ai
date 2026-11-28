import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.courses.models import Course, Enrollment
from apps.documents.models import EducationalDocument
from apps.documents.processing import chunk_text

pytestmark = pytest.mark.django_db

TEXT = ("Photosynthesis converts light energy into chemical energy stored in glucose.\n\n"
        "The light reactions happen in the thylakoid membranes and produce ATP and NADPH.\n\n"
        "The Calvin cycle uses ATP and NADPH to fix carbon dioxide into sugar in the stroma.\n\n"
        "Cellular respiration releases energy from glucose in the mitochondria.")


def txt(name="bio.txt", body=TEXT):
    return SimpleUploadedFile(name, body.encode(), content_type="text/plain")


def test_chunking():
    ch = chunk_text("word " * 1000)
    assert len(ch) > 3 and all(len(c) <= 1100 for c in ch)
    assert chunk_text("Short but fine text here for chunk.") == ["Short but fine text here for chunk."]


def test_upload_validation(auth, teacher):
    c = auth(teacher)
    assert c.post("/api/documents/", {"file": SimpleUploadedFile("x.exe", b"MZ")}, format="multipart").status_code == 400
    assert c.post("/api/documents/", {"file": SimpleUploadedFile("x.pdf", b"not a pdf")}, format="multipart").status_code == 400
    assert c.post("/api/documents/", {"file": SimpleUploadedFile("x.txt", b"")}, format="multipart").status_code == 400
    assert c.post("/api/documents/", {}, format="multipart").status_code == 400


def test_upload_process_search_keyword(auth, teacher, student, student2, univ):
    course = Course.objects.create(title="Bio", teacher=teacher, university=univ, is_published=True)
    Enrollment.objects.create(student=student, course=course)
    r = auth(teacher).post("/api/documents/", {"file": txt(), "course": course.id}, format="multipart")
    assert r.status_code == 201 and r.data["status"] == "ready" and r.data["is_approved"] and r.data["chunk_count"] >= 1
    assert r.data["embedded"] is False  # no AI configured: honest flag
    s = auth(student).post("/api/documents/search/", {"query": "Calvin cycle carbon dioxide"}, format="json")
    assert s.data["method"] == "keyword" and "Calvin" in s.data["results"][0]["snippet"]
    # unenrolled student sees nothing
    assert auth(student2).post("/api/documents/search/", {"query": "Calvin cycle"}, format="json").data["results"] == []
    assert auth(student2).get(f"/api/documents/{r.data['id']}/").status_code == 404


def test_student_cannot_attach_to_course(auth, student, teacher, univ):
    course = Course.objects.create(title="Bio", teacher=teacher, university=univ, is_published=True)
    r = auth(student).post("/api/documents/", {"file": txt(), "course": course.id}, format="multipart")
    assert r.status_code == 403
    r = auth(student).post("/api/documents/", {"file": txt()}, format="multipart")
    assert r.status_code == 201 and not r.data["is_approved"]


def test_plan_document_limit(auth, student):
    c = auth(student)
    for i in range(3):
        assert c.post("/api/documents/", {"file": txt(f"f{i}.txt")}, format="multipart").status_code == 201
    assert c.post("/api/documents/", {"file": txt("f9.txt")}, format="multipart").status_code == 400


def test_embeddings_and_vector_search(auth, teacher, fake_ai, univ):
    course = Course.objects.create(title="Bio", teacher=teacher, university=univ, is_published=True)
    r = auth(teacher).post("/api/documents/", {"file": txt(), "course": course.id}, format="multipart")
    assert r.data["embedded"] is True
    s = auth(teacher).post("/api/documents/search/", {"query": "mitochondria respiration glucose"}, format="json")
    assert s.data["method"] == "vector" and s.data["results"]


def test_docx_extraction(auth, teacher, tmp_path):
    import docx
    d = docx.Document()
    d.add_paragraph("Newton's second law states that force equals mass times acceleration for any object.")
    buf = io.BytesIO()
    d.save(buf)
    r = auth(teacher).post("/api/documents/", {"file": SimpleUploadedFile("p.docx", buf.getvalue())}, format="multipart")
    assert r.status_code == 201 and r.data["status"] == "ready"
    s = auth(teacher).post("/api/documents/search/", {"query": "force mass acceleration"}, format="json")
    assert s.data["results"]
