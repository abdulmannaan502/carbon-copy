# Single-image deployment: React build is served by the FastAPI app (same origin, no CORS).
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
# "/" makes the app call the API on its own origin.
ENV VITE_API_BASE_URL=/
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////tmp/carbon_copy.db \
    STATIC_DIR=/srv/static \
    MESSAGING_MODE=DEMO
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=web /web/dist ./static
EXPOSE 8000
# Seed the deterministic synthetic dataset, then serve.
CMD ["sh", "-c", "python -m app.db.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
