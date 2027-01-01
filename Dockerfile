FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend CLINICALVAULT_DB=/data/clinicalvault.sqlite3
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /app/requirements.txt \
    && useradd --create-home --uid 10001 clinicalvault \
    && mkdir -p /data \
    && chown clinicalvault:clinicalvault /data
COPY backend /app/backend
COPY frontend /app/frontend
COPY configs /app/configs
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1
CMD ["uvicorn", "clinicalvault.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
