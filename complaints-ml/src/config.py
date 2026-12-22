"""Lecture de params.yaml et chemins du projet."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent


def project_path(relative: str | Path) -> Path:
    """Chemin absolu à partir de la racine du dépôt (les chemins de params.yaml sont relatifs)."""
    path = Path(relative)
    return path if path.is_absolute() else ROOT / path


def params_path() -> Path:
    return Path(os.environ.get("COMPLAINTS_PARAMS", ROOT / "params.yaml"))


@lru_cache(maxsize=4)
def _load(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def load_params(path: str | Path | None = None) -> dict[str, Any]:
    """Paramètres du pipeline ; COMPLAINTS_PARAMS permet de pointer vers un autre fichier (tests, CI)."""
    return _load(str(path or params_path()))


def class_mapping(params: dict[str, Any] | None = None) -> dict[str, str | None]:
    params = params or load_params()
    classes = params["classes"]
    mapping: dict[str, str | None] = {product: None for product in classes.get("excluded", [])}
    for label, products in classes["groups"].items():
        for product in products:
            mapping[product] = label
    return mapping


def reports_dir(params: dict[str, Any]) -> Path:
    """Dossier des rapports (métriques, figures, statistiques) ; configurable pour les tests."""
    return project_path(params.get("reports_dir", "reports"))


def ensure_parent(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
