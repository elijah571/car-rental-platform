FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Installed first and identically in every service, so Docker downloads uv only once.
RUN pip install --no-cache-dir --timeout 120 --retries 10 uv

WORKDIR /app

COPY services/auth-service/pyproject.toml services/auth-service/uv.lock services/auth-service/README.md ./
COPY services/auth-service/app ./app
COPY services/auth-service/alembic.ini ./alembic.ini
COPY services/auth-service/alembic ./alembic

RUN UV_HTTP_TIMEOUT=300 uv sync --locked --no-dev \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "uv run --locked --no-sync alembic upgrade head && exec uv run --locked --no-sync uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
