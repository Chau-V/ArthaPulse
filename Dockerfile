# Multi-arch (linux/amd64 & linux/arm64) production container for ArthaPulse API & ARQ Worker
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PYTHONIOENCODING=utf-8

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/requirements.txt

COPY arthapulse /app/arthapulse
COPY .agents /app/.agents
COPY serve_engine.py worker.py run_pipeline.py /app/

RUN useradd --create-home --shell /bin/bash appuser && \
    mkdir -p /app/data /app/output && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 5678

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5678/health', timeout=3)"

CMD ["uvicorn", "serve_engine:app", "--host", "0.0.0.0", "--port", "5678", "--workers", "2"]
