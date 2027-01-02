FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Installed first and identically in every service, so Docker downloads uv only once.
RUN pip install --no-cache-dir --timeout 120 --retries 10 uv

WORKDIR /workspace/services/booking-service

COPY shared/platform-security /workspace/shared/platform-security
COPY services/booking-service/pyproject.toml services/booking-service/uv.lock services/booking-service/README.md ./
COPY services/booking-service/app ./app
COPY services/booking-service/alembic.ini ./alembic.ini
COPY services/booking-service/alembic ./alembic

RUN UV_HTTP_TIMEOUT=300 uv sync --locked --no-dev \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /workspace
USER appuser

EXPOSE 8001

CMD ["sh", "-c", "uv run --locked --no-sync alembic upgrade head && exec uv run --locked --no-sync uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001}"]
