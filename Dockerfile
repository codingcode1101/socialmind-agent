# Local-First SocialMind Agent Container
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SOCIALMIND_DATA_DIR=/app/data \
    SOCIALMIND_DB_PATH=/app/data/processed/socialmind.db \
    SOCIALMIND_MEMORY_DIR=/app/data/memory \
    SOCIALMIND_TRACE_DIR=/app/data/processed/traces

WORKDIR /app

# Install uv for fast deterministic dependency sync
RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY skills ./skills

RUN uv sync --frozen --no-dev \
    && useradd --create-home --shell /bin/bash socialmind \
    && mkdir -p /app/data/raw /app/data/processed /app/data/memory \
    && chown -R socialmind:socialmind /app

USER socialmind

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uv", "run", "--no-sync", "uvicorn", "socialmind.api.server:app", "--host", "0.0.0.0", "--port", "8000"]
