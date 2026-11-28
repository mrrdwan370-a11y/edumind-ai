# Single-container build: React frontend served by Django (WhiteNoise). Used by Render.
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --legacy-peer-deps
COPY frontend/ .
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FRONTEND_DIST=/app/frontend_dist
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY --from=web /web/dist /app/frontend_dist
COPY start.sh /start.sh
RUN chmod +x /start.sh && mkdir -p /app/media /app/staticfiles
EXPOSE 10000
CMD ["/start.sh"]
