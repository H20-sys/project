"""Étape 5 du pipeline : évaluation sur le jeu de test et enregistrement dans MLflow.

Sorties : reports/metrics.json (métriques DVC), per_class.json, confusion_matrix.{json,png},
errors.json (analyse des erreurs), models/evaluation.json (métriques de test, version enregistrée).
Le modèle est enregistré dans le registre MLflow ; s'il dépasse le seuil minimal, il reçoit
l'alias « challenger ».
La promotion en « champion » passe par la porte de qualité : python -m src.registry promote.
"""

from __future__ import annotations

import json
import logging
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

from src import tracking
from src.config import ensure_parent, load_params, project_path, reports_dir

logger = logging.getLogger(__name__)


def compute_metrics(y_true, y_pred, labels: list[str]) -> dict:
    return {
        "f1_macro": float(f1_score(y_true, y_pred, average="macro", labels=labels)),
        "f1_weighted": float(f1_score(y_true, y_pred, average="weighted", labels=labels)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
    }


def top_confusions(df: pd.DataFrame, k: int = 10, examples: int = 2) -> list[dict]:
    """Paires (vraie classe, classe prédite) les plus fréquentes, avec quelques extraits."""
    errors = df[df["label"] != df["pred"]]
    pairs = errors.groupby(["label", "pred"]).size().sort_values(ascending=False).head(k)
    out = []
    for (true, pred), count in pairs.items():
        sample = errors[(errors["label"] == true) & (errors["pred"] == pred)].head(examples)
        out.append(
            {
                "true": true,
                "pred": pred,
                "count": int(count),
                "examples": [t[:300] for t in sample["text"]],
            }
        )
    return out


def measure_latency(model, texts: list[str], n: int = 200) -> dict[str, float]:
    """Latence d'une prédiction unitaire (texte seul, comme POST /v1/predict), en millisecondes."""
    timings = []
    for text in texts[:n]:
        start = time.perf_counter()
        model.predict_proba([text])
        timings.append((time.perf_counter() - start) * 1000)
    return {
        "latency_p50_ms": float(np.percentile(timings, 50)),
        "latency_p95_ms": float(np.percentile(timings, 95)),
    }


def plot_confusion(matrix: np.ndarray, labels: list[str], path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    normalized = matrix / matrix.sum(axis=1, keepdims=True).clip(min=1)
    fig, ax = plt.subplots(figsize=(8, 7))
    image = ax.imshow(normalized, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Classe prédite")
    ax.set_ylabel("Vraie classe")
    ax.set_title("Matrice de confusion (jeu de test, normalisée par ligne)")
    for i in range(len(labels)):
        for j in range(len(labels)):
            value = normalized[i, j]
            ax.text(j, i, f"{value:.2f}", ha="center", va="center", color="white" if value > 0.5 else "black")
    fig.colorbar(image, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def evaluate(model, test_df: pd.DataFrame, params: dict) -> dict:
    cfg = params["evaluate"]
    labels = [str(c) for c in model.classes_]
    texts = test_df["text"].tolist()
    pred = model.predict(texts)
    df = test_df.assign(pred=pred)
    metrics = compute_metrics(df["label"], df["pred"], labels)
    metrics.update(measure_latency(model, texts, cfg["latency_samples"]))
    metrics["passes_min_threshold"] = metrics["f1_macro"] >= cfg["min_f1_macro"]
    metrics["reaches_target"] = metrics["f1_macro"] >= cfg["target_f1_macro"]
    matrix = confusion_matrix(df["label"], df["pred"], labels=labels)
    per_class = classification_report(df["label"], df["pred"], labels=labels, output_dict=True, zero_division=0)
    return {
        "metrics": metrics,
        "labels": labels,
        "confusion_matrix": matrix,
        "per_class": {k: v for k, v in per_class.items() if k in labels},
        "errors": top_confusions(df),
        "rows_test": len(df),
    }


def register(params: dict, run_info: dict, result: dict, paths: dict) -> dict | None:
    """Journalise le test dans le run d'entraînement, puis crée une version du modèle."""
    mlflow = tracking.setup(params["mlflow"]["experiment"])
    from mlflow import MlflowClient

    metrics = result["metrics"]
    with mlflow.start_run(run_id=run_info["run_id"]):
        mlflow.log_metrics(
            {
                "f1_macro_test": metrics["f1_macro"],
                "f1_weighted_test": metrics["f1_weighted"],
                "accuracy_test": metrics["accuracy"],
                "latency_p95_ms": metrics["latency_p95_ms"],
            }
        )
        for path in paths.values():
            mlflow.log_artifact(str(path), artifact_path="evaluation")
        if not params["mlflow"].get("register", True):
            return None
        name = params["mlflow"]["model_name"]
        version = mlflow.register_model(run_info["model_uri"], name)
    client = MlflowClient()
    tags = {
        "f1_macro_test": f"{metrics['f1_macro']:.4f}",
        "accuracy_test": f"{metrics['accuracy']:.4f}",
        "passes_min_threshold": str(metrics["passes_min_threshold"]),
        "git_commit": tracking.git_commit(),
        "data_version": tracking.dvc_data_version(),
    }
    for key, value in tags.items():
        client.set_model_version_tag(name, version.version, key, value)
    if metrics["passes_min_threshold"]:
        client.set_registered_model_alias(name, "challenger", version.version)
        logger.info("Version %s enregistrée avec l'alias challenger", version.version)
    else:
        logger.warning("F1 macro sous le seuil : version %s enregistrée sans alias", version.version)
    return {"model_name": name, "version": version.version}


def run(params: dict | None = None) -> dict:
    params = params or load_params()
    model_dir = project_path(params["train"]["output_dir"])
    model = joblib.load(model_dir / "model.joblib")
    test_df = pd.read_parquet(project_path(params["split"]["output_dir"]) / "test.parquet")
    result = evaluate(model, test_df, params)

    out = reports_dir(params)
    paths = {
        "metrics": ensure_parent(out / "metrics.json"),
        "per_class": out / "per_class.json",
        "confusion_json": out / "confusion_matrix.json",
        "confusion_png": out / "confusion_matrix.png",
        "errors": out / "errors.json",
    }
    paths["metrics"].write_text(json.dumps(result["metrics"], indent=2), encoding="utf-8", newline="\n")
    paths["per_class"].write_text(json.dumps(result["per_class"], indent=2), encoding="utf-8", newline="\n")
    paths["confusion_json"].write_text(
        json.dumps({"labels": result["labels"], "matrix": result["confusion_matrix"].tolist()}, indent=2),
        encoding="utf-8",
        newline="\n",
    )
    paths["errors"].write_text(json.dumps(result["errors"], indent=2), encoding="utf-8", newline="\n")
    plot_confusion(result["confusion_matrix"], result["labels"], paths["confusion_png"])
    logger.info("Test : %s", result["metrics"])

    # Sortie propre à cette étape : model_info.json appartient à l'étape train (règle DVC).
    info = json.loads((model_dir / "model_info.json").read_text(encoding="utf-8"))
    evaluation = {"test_metrics": result["metrics"], "registered": None}
    if tracking.tracking_enabled() and "mlflow" in info:
        evaluation["registered"] = register(params, info["mlflow"], result, paths)
    (model_dir / "evaluation.json").write_text(json.dumps(evaluation, indent=2), encoding="utf-8", newline="\n")
    return result["metrics"]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(), indent=2))
