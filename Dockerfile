FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////data/contextiq.db \
    UPLOAD_DIR=/data/uploads
WORKDIR /app

COPY backend/ /app/
RUN pip install --no-cache-dir . \
    && groupadd --system contextiq \
    && useradd --system --gid contextiq --home-dir /app contextiq \
    && mkdir -p /data/uploads \
    && chown -R contextiq:contextiq /data

USER contextiq
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
