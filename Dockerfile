FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/app \
    XDG_CACHE_HOME=/app/.cache \
    OLLAMA_HOST=http://ollama:11434

WORKDIR /app

# Install Python dependencies first for better layer caching.
COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt

# Copy only runtime artifacts (never .git, .venv, .env, or test scripts).
COPY backend/app /app/backend/app
COPY frontend /app/frontend
COPY data/raw /app/data/raw

# Create a dedicated non-root runtime user.
RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin appuser

# Run trusted-source SHA-256 verification and build the ChromaDB index at
# image build time. Fails the build if any policy file is missing or modified.
RUN mkdir -p /app/data/chroma /app/data/runtime /app/.cache \
    && cd /app/backend \
    && python -m app.services.ingestion \
    && chown -R root:root /app/data/raw /app/backend/app /app/frontend \
    && chmod -R a-w /app/data/raw /app/backend/app /app/frontend \
    && chown -R appuser:appuser /app/data/chroma /app/data/runtime /app/.cache

WORKDIR /app/backend
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; port=os.getenv('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=3).read()"

# Never run with --reload in production; suppress Server header disclosure.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --no-server-header"]
