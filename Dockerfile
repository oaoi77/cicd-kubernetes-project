# Trusted, small official Python base image
FROM python:3.12-slim

# Version is passed in at build time (docker build --build-arg APP_VERSION=...)
ARG APP_VERSION=v1.0.0

# Python settings: no .pyc files, unbuffered logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000 \
    APP_VERSION=${APP_VERSION}

WORKDIR /app

# Apply OS security updates (fixes vulnerabilities found by Trivy)
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Install dependencies first (cached layer when only code changes)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/

# Run as a non-root user for security
RUN useradd --create-home appuser
USER appuser

EXPOSE 5000

# Container health check: call /health every 30s
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\",\"5000\")}/health')" || exit 1

# Start the app with gunicorn (production server).
# 1 worker because tasks are stored in memory, threads handle concurrent requests.
CMD gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 app.main:app
