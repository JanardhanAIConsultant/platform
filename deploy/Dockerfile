# Build from the repository root: docker build -f deploy/Dockerfile .
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY packages/ packages/
COPY backend/ backend/
RUN uv sync --frozen --no-dev --no-editable --package cohort-api --extra openai
COPY --from=web /web/dist static
ENV COHORT_STATIC_DIR=/app/static
RUN useradd -r app
USER app
EXPOSE 8000
CMD [".venv/bin/uvicorn", "cohort_api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
