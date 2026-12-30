FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
ENV FASTEMBED_CACHE_PATH=/app/models

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY src/ src/
RUN uv sync --locked --no-dev

RUN /app/.venv/bin/python -c "from fastembed import TextEmbedding; from handbook_assistant.store import MODEL_NAME; TextEmbedding(MODEL_NAME)"

COPY --from=web /web/dist frontend/dist

RUN useradd --create-home app && chown -R app /app/models
USER app

CMD ["sh", "-c", "exec /app/.venv/bin/uvicorn handbook_assistant.api:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*'"]
