# syntax=docker/dockerfile:1.7
# Job d'entraînement, lancé à la demande : dvc repro puis enregistrement dans MLflow.
# docker compose monte la racine du dépôt Git dans /repo et travaille dans /repo/complaints-ml
# (code, params.yaml, fichiers .dvc) ; .git est à la racine, au-dessus du projet.
ARG PYTHON_IMAGE=python:3.11.14-slim-trixie

FROM ${PYTHON_IMAGE} AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements/train.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt \
    && pip uninstall -y pip setuptools

FROM ${PYTHON_IMAGE} AS runtime
LABEL org.opencontainers.image.title="complaints-train"
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    HOME=/tmp \
    MLFLOW_DISABLE_AGENT_HINT=1
# Correctifs de sécurité Debian (Trivy bloque les critiques corrigeables), puis git pour DVC.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory '*'
RUN python -m pip uninstall -y pip setuptools wheel || true
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app
COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
USER app
CMD ["dvc", "repro"]
