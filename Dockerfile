# Multi-stage zero-cost Render container building compiled Vite PWA + Python 3.11 FastAPI
# Needed because Render's native Python runtime does not preinstall Node.js/npm.

FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SERVE_SPA=true \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    ENVIRONMENT=production \
    TRUSTED_PROXY_COUNT=1

WORKDIR /app/backend

# Create non-root user for hardened runtime execution
RUN addgroup --system civicpulse && adduser --system --ingroup civicpulse civicpulse

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/alembic.ini ./alembic.ini
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

RUN chown -R civicpulse:civicpulse /app
USER civicpulse

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
