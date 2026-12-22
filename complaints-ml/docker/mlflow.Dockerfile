# syntax=docker/dockerfile:1.7
# Serveur MLflow : suivi des expériences et registre des modèles.
# Métadonnées dans PostgreSQL, artefacts dans le volume /mlartifacts (servis par le serveur).
ARG PYTHON_IMAGE=python:3.11.14-slim-trixie

FROM ${PYTHON_IMAGE} AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements/mlflow.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt \
    && pip uninstall -y pip setuptools

FROM ${PYTHON_IMAGE} AS runtime
LABEL org.opencontainers.image.title="complaints-mlflow"
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    MLFLOW_DISABLE_AGENT_HINT=1 \
    MLFLOW_WORKERS=2 \
    MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false \
    MLFLOW_ALLOWED_HOSTS="mlflow,mlflow:5000,localhost,localhost:5000,127.0.0.1,127.0.0.1:5000"
# Correctifs de sécurité Debian publiés après l'image de base (OpenSSL, Perl...) :
# Trivy bloque toute vulnérabilité critique corrigeable.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
RUN python -m pip uninstall -y pip setuptools wheel || true \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /tmp --shell /usr/sbin/nologin app \
    && mkdir -p /mlartifacts && chown app:app /mlartifacts
COPY --from=builder /opt/venv /opt/venv
USER app
EXPOSE 5000
HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=5 \
    CMD ["python", "-c", "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=3).status == 200 else 1)"]
# MLFLOW_BACKEND_STORE_URI (postgresql+psycopg2://...) est fourni par docker compose à partir du fichier .env.
# Mémoire (limite 1 Go) : par défaut, MLflow 3.19 lance 4 workers et une dizaine de processus de tâches
# (huey, environ 130 Mo chacun, pour les fonctions d'IA générative inutilisées ici) : ils étaient tués en
# boucle. Avec 2 workers et les tâches désactivées : environ 650 Mo.
CMD ["sh", "-c", "exec mlflow server --backend-store-uri \"$MLFLOW_BACKEND_STORE_URI\" --artifacts-destination /mlartifacts --serve-artifacts --host 0.0.0.0 --port 5000 --workers \"$MLFLOW_WORKERS\" --allowed-hosts \"$MLFLOW_ALLOWED_HOSTS\""]
