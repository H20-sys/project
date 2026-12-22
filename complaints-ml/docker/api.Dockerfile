# syntax=docker/dockerfile:1.7
# API FastAPI : charge le modèle champion depuis MLflow, ne s'entraîne jamais.
ARG PYTHON_IMAGE=python:3.11.14-slim-trixie

# --- Étape 1 : dépendances dans un environnement virtuel --------------------------
FROM ${PYTHON_IMAGE} AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements/api.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt \
    && pip uninstall -y pip setuptools

# --- Étape 2 : image d'exécution minimale, utilisateur non root ---------------------
FROM ${PYTHON_IMAGE} AS runtime
LABEL org.opencontainers.image.title="complaints-api" \
      org.opencontainers.image.description="API de classification des réclamations clients"
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    HOME=/tmp \
    MLFLOW_DISABLE_AGENT_HINT=1 \
    FEEDBACK_PATH=/app/data/feedback/feedback.jsonl
# Correctifs de sécurité Debian publiés après l'image de base (OpenSSL, Perl...) :
# Trivy bloque toute vulnérabilité critique corrigeable.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
RUN python -m pip uninstall -y pip setuptools wheel || true \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
# src/ est nécessaire : le modèle enregistré référence src.cleaning.clean_text.
COPY src/ src/
COPY api/ api/
RUN mkdir -p /app/data/feedback && chown -R app:app /app/data
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"]
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
