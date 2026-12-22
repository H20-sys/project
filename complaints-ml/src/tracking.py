"""Aides MLflow : configuration, lien avec le commit Git et la version des données."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess  # nosec B404 - appel fixe à git, sans entrée utilisateur
from pathlib import Path
from typing import Any

import yaml

from src.config import ROOT, project_path


def tracking_enabled() -> bool:
    return os.environ.get("MLFLOW_DISABLED", "").lower() not in {"1", "true", "yes"}


def tracking_uri() -> str:
    """Serveur MLflow si MLFLOW_TRACKING_URI est défini, sinon base SQLite locale (mlflow.db)."""
    return os.environ.get("MLFLOW_TRACKING_URI") or f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}"


def setup(experiment: str):
    import mlflow

    mlflow.set_tracking_uri(tracking_uri())
    mlflow.set_experiment(experiment)
    return mlflow


def git_commit() -> str:
    git = shutil.which("git")
    if not git:
        return "unknown"
    try:
        out = subprocess.run(  # noqa: S603  # nosec B603 - commande fixe
            [git, "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10, check=True
        )
        return out.stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def file_md5(path: str | Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with open(project_path(path), "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dvc_data_version(dvc_file: str = "data/raw/complaints.csv.dvc") -> str:
    """Empreinte md5 enregistrée par DVC pour les données brutes : la « version des données »."""
    path = project_path(dvc_file)
    if not path.exists():
        return "untracked"
    meta = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    outs = meta.get("outs") or [{}]
    return str(outs[0].get("md5", "unknown"))


def flatten(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """{'tfidf': {'min_df': 3}} -> {'tfidf.min_df': 3}, pour mlflow.log_params."""
    flat: dict[str, Any] = {}
    for key, value in data.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            flat.update(flatten(value, f"{name}."))
        else:
            flat[name] = value
    return flat


def run_tags(train_path: str | Path) -> dict[str, str]:
    return {
        "git_commit": git_commit(),
        "data_version": dvc_data_version(),
        "train_md5": file_md5(train_path),
    }
