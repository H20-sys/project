"""Chargement et service du modèle. L'API ne fait que prédire : elle n'entraîne jamais.

Sources (MODEL_SOURCE) :
- mlflow : models:/complaint-classifier@champion depuis le registre MLflow (production) ;
- local  : models/model.joblib produit par `dvc repro` (développement) ;
- dummy  : modèle factice à mots-clés (contrat v0, interdit en production).
"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import joblib

from api.config import Settings
from src.features import top_k
from src.labels import label_fr

logger = logging.getLogger("api.model")


@dataclass
class LoadedModel:
    model: object
    version: str
    source: str
    name: str
    alias: str | None = None
    trained_at: str | None = None
    metrics: dict[str, float] = field(default_factory=dict)
    run_id: str | None = None

    @property
    def classes(self) -> list[str]:
        return [str(c) for c in self.model.classes_]

    def info(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "alias": self.alias,
            "source": self.source,
            "trained_at": self.trained_at,
            "metrics": self.metrics,
            "classes": [{"label": c, "label_fr": label_fr(c)} for c in self.classes],
            "run_id": self.run_id,
        }


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


class ModelNotReady(RuntimeError):
    pass


class ModelService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._current: LoadedModel | None = None
        self._lock = threading.Lock()

    @property
    def ready(self) -> bool:
        return self._current is not None

    @property
    def current(self) -> LoadedModel:
        current = self._current
        if current is None:
            raise ModelNotReady("Modèle non chargé.")
        return current

    def load(self) -> LoadedModel:
        """Charge le modèle puis le remplace d'un seul coup : les requêtes en cours gardent l'ancien."""
        loader = {"mlflow": self._load_mlflow, "local": self._load_local, "dummy": self._load_dummy}
        loaded = loader[self.settings.model_source]()
        with self._lock:
            self._current = loaded
        logger.info("Modèle chargé", extra={"source": loaded.source, "model_version": loaded.version})
        return loaded

    def _load_mlflow(self) -> LoadedModel:
        import mlflow
        import mlflow.sklearn
        from mlflow import MlflowClient

        if self.settings.mlflow_tracking_uri:
            mlflow.set_tracking_uri(self.settings.mlflow_tracking_uri)
        client = MlflowClient()
        name, alias = self.settings.model_name, self.settings.model_alias
        version = client.get_model_version_by_alias(name, alias)
        model = mlflow.sklearn.load_model(f"models:/{name}/{version.version}")
        run = client.get_run(version.run_id)
        metrics = {k: float(v) for k, v in run.data.metrics.items() if k.endswith("_test") or k.endswith("_val")}
        trained_at = datetime.fromtimestamp(run.info.start_time / 1000, UTC).isoformat(timespec="seconds")
        return LoadedModel(model, str(version.version), "mlflow", name, alias, trained_at, metrics, version.run_id)

    def _load_local(self) -> LoadedModel:
        path = Path(self.settings.local_model_path)
        model = joblib.load(path)
        info = _read_json(path.with_name("model_info.json"))
        evaluation = _read_json(path.with_name("evaluation.json"))
        metrics = {
            f"{k}_test": float(v)
            for k, v in evaluation.get("test_metrics", {}).items()
            if isinstance(v, int | float) and not isinstance(v, bool)
        }
        metrics.update({k: float(v) for k, v in info.get("metrics", {}).items()})
        version = str((evaluation.get("registered") or {}).get("version", "local"))
        return LoadedModel(model, version, "local", self.settings.model_name, None, info.get("trained_at"), metrics)

    def _load_dummy(self) -> LoadedModel:
        from api.dummy_model import DummyKeywordModel

        return LoadedModel(DummyKeywordModel(), "dummy-0", "dummy", "dummy-keyword-model")

    def predict(self, texts: list[str]) -> tuple[list[dict], str]:
        current = self.current
        results = []
        for ranking in top_k(current.model, texts, k=3):
            label, confidence = ranking[0]
            results.append(
                {
                    "label": label,
                    "label_fr": label_fr(label),
                    "confidence": round(confidence, 4),
                    "top3": [{"label": c, "label_fr": label_fr(c), "probability": round(p, 4)} for c, p in ranking],
                }
            )
        return results, current.version
