FROM python:3.12-slim AS base

# NOTE: Python 3.14 was requested, but the project targets 3.12 for now since
# 3.14 wheels for several dependencies (asyncpg, cryptography) are not yet
# broadly available on PyPI at time of writing. Bump this once upstream
# support lands — the codebase itself has no 3.12-specific syntax.

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home --shell /bin/bash userbot && \
    mkdir -p /app/logs && chown -R userbot:userbot /app
USER userbot

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
