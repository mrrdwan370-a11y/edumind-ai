"""Document pipeline: validate -> extract -> chunk -> embed -> search."""
import io
import math
import re
import zipfile
from pathlib import Path

from django.conf import settings
from rest_framework.exceptions import ValidationError

from .models import DocumentChunk, EducationalDocument

CHUNK_CHARS = 900
OVERLAP_CHARS = 150


def validate_upload(f):
    ext = Path(f.name).suffix.lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationError({"file": f"Unsupported file type. Allowed: {', '.join(sorted(settings.ALLOWED_UPLOAD_EXTENSIONS))}"})
    if f.size > settings.MAX_UPLOAD_BYTES:
        raise ValidationError({"file": f"File too large (max {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB)."})
    if f.size == 0:
        raise ValidationError({"file": "File is empty."})
    head = f.read(8)
    f.seek(0)
    if ext == ".pdf" and not head.startswith(b"%PDF"):
        raise ValidationError({"file": "File content is not a valid PDF."})
    if ext == ".docx" and not head.startswith(b"PK"):
        raise ValidationError({"file": "File content is not a valid DOCX."})
    if ext == ".txt" and b"\x00" in f.read(2048):
        f.seek(0)
        raise ValidationError({"file": "File content is not plain text."})
    f.seek(0)
    return ext.lstrip(".")


def extract_pages(path, file_type):
    """Returns list of (page_number|None, text)."""
    if file_type == "pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        return [(i + 1, (p.extract_text() or "")) for i, p in enumerate(reader.pages)]
    if file_type == "docx":
        with zipfile.ZipFile(path) as z:  # reject zip bombs before parsing
            if sum(i.file_size for i in z.infolist()) > 200 * 1024 * 1024:
                raise ValueError("DOCX is too large when decompressed.")
        import docx
        d = docx.Document(path)
        parts = [p.text for p in d.paragraphs if p.text.strip()]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        return [(None, "\n".join(parts))]
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return [(None, raw.decode(enc))]
        except UnicodeDecodeError:
            continue
    return [(None, "")]


def chunk_text(text, size=CHUNK_CHARS, overlap=OVERLAP_CHARS):
    text = re.sub(r"[ \t]+", " ", text).strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        while len(p) > size:  # split very long paragraphs on sentence/space boundaries
            cut = max(p.rfind(". ", 0, size), p.rfind(" ", 0, size))
            cut = cut + 1 if cut > size // 2 else size
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(p[:cut].strip())
            p = p[max(cut - overlap, 1):].strip() if len(p) - cut > overlap else p[cut:].strip()
        if len(cur) + len(p) + 1 <= size:
            cur = f"{cur}\n{p}".strip()
        else:
            if cur:
                chunks.append(cur)
            cur = (cur[-overlap:] + "\n" + p).strip() if cur and overlap and len(cur) > overlap and len(p) + overlap <= size else p
    if cur:
        chunks.append(cur)
    return [c for c in chunks if len(c.strip()) > 20]


def process_document(doc_id):
    from apps.ai_tutor import gateway
    from apps.ai_tutor.providers import AINotConfigured, AIProviderError, get_provider
    doc = EducationalDocument.objects.get(pk=doc_id)
    doc.status, doc.error, doc.embedded = EducationalDocument.Status.PROCESSING, "", False
    doc.save(update_fields=["status", "error", "embedded"])
    try:
        pages = extract_pages(doc.file.path, doc.file_type)
        items = []
        for page, text in pages:
            for c in chunk_text(text):
                items.append((page, c))
        if not items:
            raise ValueError("No extractable text found (scanned PDFs need OCR, which is not supported).")
        doc.chunks.all().delete()
        DocumentChunk.objects.bulk_create([DocumentChunk(document=doc, index=i, content=c, page=pg) for i, (pg, c) in enumerate(items)])
    except Exception as e:  # noqa: BLE001 - surfaced to the uploader
        doc.status, doc.error = EducationalDocument.Status.FAILED, f"Extraction failed: {e}"[:300]
        doc.save(update_fields=["status", "error"])
        return doc
    doc.status = EducationalDocument.Status.READY
    doc.save(update_fields=["status"])
    # Embeddings are optional: without a configured provider, search falls back to keyword ranking.
    if get_provider().is_configured():
        try:
            chunks = list(doc.chunks.all())
            res = gateway.embed(doc.owner, [c.content for c in chunks])
            for c, v in zip(chunks, res.vectors):
                c.embedding = v
            DocumentChunk.objects.bulk_update(chunks, ["embedding"])
            doc.embedded = True
            doc.save(update_fields=["embedded"])
        except (AIProviderError, AINotConfigured) as e:
            doc.error = f"Embeddings failed, keyword search will be used: {e.detail}"[:300]
            doc.save(update_fields=["error"])
    return doc


# ---------- retrieval ----------
STOP = set("a an the of to in on for and or is are was were be by with as at from that this it its what how why which do does into than then so".split())


def tokenize(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 1]


def keyword_rank(query, chunks, k):
    """BM25 over the candidate chunks."""
    q = tokenize(query)
    if not q:
        return []
    docs = [tokenize(c.content) for c in chunks]
    n = len(docs) or 1
    avg = sum(len(d) for d in docs) / n or 1
    df = {t: sum(1 for d in docs if t in d) for t in set(q)}
    scored = []
    for c, d in zip(chunks, docs):
        score = 0.0
        for t in set(q):
            f = d.count(t)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(d) / avg))
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]


def vector_rank(qvec, chunks, k):
    """Cosine similarity in pure Python (no numpy needed)."""
    with_emb = [c for c in chunks if c.embedding]
    if not with_emb:
        return []
    qn = math.sqrt(sum(x * x for x in qvec)) + 1e-9
    scored = []
    for c in with_emb:
        e = c.embedding
        if len(e) != len(qvec):
            continue
        sim = sum(a * b for a, b in zip(e, qvec)) / ((math.sqrt(sum(x * x for x in e)) + 1e-9) * qn)
        if sim > 0.2:
            scored.append((float(sim), c))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]


def search_chunks(user, query, chunks_qs, k=5):
    """Rank candidate chunks. Uses embeddings when both the query and chunks can be embedded, else BM25."""
    from apps.ai_tutor import gateway
    from apps.ai_tutor.providers import AIProviderError, get_provider
    chunks = list(chunks_qs.select_related("document"))
    if not chunks:
        return [], "none"
    if get_provider().is_configured() and any(c.embedding for c in chunks):
        try:
            qv = gateway.embed(user, [query], feature="embedding_query").vectors[0]
            res = vector_rank(qv, chunks, k)
            if res:
                return res, "vector"
        except AIProviderError:
            pass
    return keyword_rank(query, chunks, k), "keyword"
