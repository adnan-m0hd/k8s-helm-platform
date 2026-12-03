FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY runbooks/ ./runbooks/

RUN useradd --uid 1000 --create-home --shell /usr/sbin/nologin appuser && \
    chown -R appuser:appuser /app

USER 1000

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "4", "--timeout", "90", "--worker-tmp-dir", "/tmp", "app:app"]
