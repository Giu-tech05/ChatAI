FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY backend/app/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && useradd --create-home appuser \
    && mkdir -p /data/documents \
    && chown -R appuser:appuser /data/documents

COPY --chown=appuser:appuser backend/app /app/backend/app
COPY --chown=appuser:appuser backend/alembic /app/backend/alembic
COPY --chown=appuser:appuser backend/alembic.ini /app/backend/alembic.ini

USER appuser

EXPOSE 8000

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
