# EduMind AI

Adaptive learning platform: Django + DRF + JWT backend, React + TypeScript + Tailwind frontend.
Every number shown to a student or teacher is computed from recorded evidence (answers, sessions, quiz attempts). AI output comes only from a configured provider. If no key is set, AI endpoints return a clear "not configured" error and save nothing.

## Features
- Roles: super admin, university admin, teacher, student (RBAC, university scoping, audit log).
- Student Knowledge Model: Bayesian Knowledge Tracing per topic, retention decay, confidence vs correctness, mistake categories, learning-method signals.
- Adaptive engine: difficulty targeting, daily plan, learning path, SM-2 spaced repetition, revision reminders (notifications).
- Quizzes: manual, AI-generated (strictly validated), and adaptive from the question bank. Multiple choice, true/false, short answer, step-by-step. Unclear answers go to teacher review rather than being guessed.
- Documents + RAG: upload PDF/DOCX/TXT/MD, extract, chunk, embed, search. Uses vectors when embeddings are available, BM25 otherwise. Tutor answers cite sources.
- AI tutor with a profile-aware prompt (Gemini default, OpenAI optional, modular provider layer).
- Subscriptions: Free, Student Pro, Teacher Pro, University. Usage limits return HTTP 402. Payments via mock (dev) or Stripe with a signed webhook. No card data is stored.
- Analytics for students, teachers, university admins and the platform, plus CSV reports.

## Quick start (development, SQLite)
```bash
cd backend
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # set GEMINI_API_KEY to enable AI
python manage.py migrate
python manage.py seed_demo      # demo data, works without an AI key
python manage.py runserver      # http://127.0.0.1:8000

cd ../frontend
npm install
npm run dev                     # http://localhost:5173 (proxies /api to :8000)
```
Demo logins (password `EduMind-demo-1`): `admin@edumind.test` (super admin), `uni-admin@edumind.test`, `teacher@edumind.test`, `student@edumind.test`, `student2@edumind.test`. Change or delete these before any real deployment.

## Docker (Postgres, Redis, Celery, nginx)
```bash
cp backend/.env.example backend/.env   # set DJANGO_SECRET_KEY, DJANGO_DEBUG=false, keys
docker compose up --build              # app at http://localhost:8080
docker compose exec backend python manage.py seed_demo   # optional
docker compose exec backend python manage.py createsuperuser
```
Without `REDIS_URL`, background work runs inline, so Redis and the worker are optional.

## API docs
Interactive: `/api/docs/` (Swagger UI), schema: `/api/schema/`.

## Tests
```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest -q     # 67 tests, AI mocked with a fake provider
cd frontend && npm test && npm run build
```

## Configuration
See `backend/.env.example`. Key variables: `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `AI_PROVIDER`, `GEMINI_API_KEY`, `PAYMENT_PROVIDER`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`.

## Operations
- Backups: `scripts/backup.sh` (Postgres dump, keeps 14). Back up the `media` volume too.
- Revision reminders: run `python manage.py notify_revisions` daily (cron or Celery beat).
- Security checklist before going live: set a long random `DJANGO_SECRET_KEY`; `DJANGO_DEBUG=false`; set `DJANGO_ALLOWED_HOSTS`; serve over HTTPS and enable HSTS at the proxy; remove demo accounts; use Postgres; set Stripe webhook secret; rotate API keys; run `python manage.py check --deploy`.

## Known limits
- AI features were not tested against live Gemini or Stripe here (tests use a fake provider and mock payments).
- No pgvector: embeddings are stored as JSON and searched in Python. Fine for thousands of chunks, not millions.
- No OCR: scanned PDFs yield no text and are rejected with a message.
- No PyTorch models. Mastery uses BKT, not a neural model.
- English UI only. The "quizzes" usage metric counts quiz attempts started this month.
