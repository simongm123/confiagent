# Un solo contenedor: FastAPI sirve la API, los agentes y el frontend compilado.
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim
WORKDIR /app/backend
COPY backend/pyproject.toml ./
COPY backend/confiagent ./confiagent
COPY backend/datos ./datos
RUN pip install --no-cache-dir -e .
COPY --from=web /web/dist /app/frontend/dist

ENV FRONTEND_DIST=/app/frontend/dist \
    DATABASE_URL=sqlite:////tmp/confiagent.db \
    COOKIE_SEGURA=true \
    ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false \
    PYTHONUNBUFFERED=1

RUN useradd --create-home app
USER app
CMD ["sh", "-c", "uvicorn --factory confiagent.main:crear_app --host 0.0.0.0 --port ${PORT:-8080}"]
