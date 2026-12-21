"""Étape 4 du pipeline : entraînement et sélection des hyperparamètres par validation croisée.

Sorties : models/model.joblib, models/model_info.json, reports/train.json
et un run MLflow (paramètres, métriques de validation, modèle, commit Git, version des données).
"""

from __future__ import annotations

import importlib.metadata as metadata
import json
import logging
import time
from datetime import UTC, datetime

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold

from src import tracking
from src.config import ROOT, ensure_parent, load_params, project_path, reports_dir
from src.features import build_pipeline, translate_grid

logger = logging.getLogger(__name__)

# Types que le chargement skops accepte : ceux du projet et de scikit-learn, rien d'autre.
SKOPS_TRUSTED_PREFIXES = ("src.", "sklearn.")


def skops_trusted_types(model) -> list[str]:
    """Types non standard du modèle pour skops ; refuse tout type hors du projet et de scikit-learn."""
    import skops.io as sio

    untrusted = sio.get_untrusted_types(data=sio.dumps(model))
    unexpected = [t for t in untrusted if not t.startswith(SKOPS_TRUSTED_PREFIXES)]
    if unexpected:
        raise ValueError(f"Types non autorisés dans le modèle : {unexpected}")
    return untrusted


def pip_requirements() -> list[str]:
    """Versions exactes enregistrées avec le modèle (évite l'inférence lente de MLflow)."""
    packages = ("scikit-learn", "numpy", "scipy", "pandas", "pyyaml", "skops")
    return [f"{p}=={metadata.version(p)}" for p in packages]


def fit(train_df: pd.DataFrame, params: dict) -> tuple[object, dict]:
    cfg = params["train"]
    seed = params["seed"]
    pipeline = build_pipeline(cfg, seed=seed)
    grid = translate_grid(cfg["model"], cfg.get("grid") or {})
    cv = StratifiedKFold(n_splits=cfg["cv_folds"], shuffle=True, random_state=seed)
    search = GridSearchCV(pipeline, grid or {}, scoring="f1_macro", cv=cv, n_jobs=cfg.get("n_jobs", 1), refit=True)
    start = time.perf_counter()
    search.fit(train_df["text"].tolist(), train_df["label"].tolist())
    elapsed = time.perf_counter() - start
    results = pd.DataFrame(search.cv_results_)
    report = {
        "model": cfg["model"],
        "best_params": {k: v for k, v in search.best_params_.items()},
        "cv_f1_macro": float(search.best_score_),
        "cv_results": [
            {"params": p, "mean_f1_macro": float(m), "std_f1_macro": float(s)}
            for p, m, s in zip(results["params"], results["mean_test_score"], results["std_test_score"], strict=True)
        ],
        "train_time_s": round(elapsed, 1),
    }
    return search.best_estimator_, report


def validation_metrics(model, val_df: pd.DataFrame) -> dict[str, float]:
    pred = model.predict(val_df["text"].tolist())
    return {
        "f1_macro_val": float(f1_score(val_df["label"], pred, average="macro")),
        "accuracy_val": float(accuracy_score(val_df["label"], pred)),
    }


def log_to_mlflow(model, params: dict, report: dict, info: dict, train_path) -> dict:
    tracking.setup(params["mlflow"]["experiment"])
    import mlflow
    import mlflow.sklearn

    with mlflow.start_run(run_name=f"{report['model']}-dvc") as run:
        mlflow.set_tags({**tracking.run_tags(train_path), "stage": "dvc-pipeline"})
        mlflow.log_params(
            {
                **tracking.flatten(params["train"], "train."),
                "seed": params["seed"],
                "rows_train": info["rows_train"],
                **{f"best.{k}": v for k, v in report["best_params"].items()},
            }
        )
        mlflow.log_metrics(
            {
                "cv_f1_macro": report["cv_f1_macro"],
                "f1_macro_val": info["metrics"]["f1_macro_val"],
                "accuracy_val": info["metrics"]["accuracy_val"],
                "train_time_s": report["train_time_s"],
            }
        )
        logged = mlflow.sklearn.log_model(
            sk_model=model,
            name="model",
            code_paths=[str(ROOT / "src")],
            pip_requirements=pip_requirements(),
            # Format skops (sans pickle arbitraire) : seuls les types du projet et de scikit-learn sont admis.
            skops_trusted_types=skops_trusted_types(model),
        )
        mlflow.log_dict(report, "train_report.json")
        return {"run_id": run.info.run_id, "model_uri": logged.model_uri}


def run(params: dict | None = None) -> dict:
    params = params or load_params()
    cfg = params["train"]
    data_dir = project_path(params["split"]["output_dir"])
    train_path = data_dir / "train.parquet"
    train_df = pd.read_parquet(train_path)
    val_df = pd.read_parquet(data_dir / "val.parquet")

    model, report = fit(train_df, params)
    metrics = validation_metrics(model, val_df)
    report.update(metrics)
    logger.info("CV F1 macro %.4f, validation F1 macro %.4f", report["cv_f1_macro"], metrics["f1_macro_val"])

    out_dir = project_path(cfg["output_dir"])
    joblib.dump(model, ensure_parent(out_dir / "model.joblib"))
    info = {
        "model": cfg["model"],
        "best_params": report["best_params"],
        "classes": [str(c) for c in model.classes_],
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "rows_train": len(train_df),
        "metrics": metrics,
        "git_commit": tracking.git_commit(),
        "data_version": tracking.dvc_data_version(),
    }
    if tracking.tracking_enabled():
        info["mlflow"] = log_to_mlflow(model, params, report, info, train_path)
    (out_dir / "model_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8", newline="\n")
    ensure_parent(reports_dir(params) / "train.json").write_text(
        json.dumps(
            {k: report[k] for k in ("cv_f1_macro", "f1_macro_val", "accuracy_val", "train_time_s")},
            indent=2,
        ),
        encoding="utf-8",
        newline="\n",
    )
    ensure_parent(reports_dir(params) / "cv_results.json").write_text(
        json.dumps(report["cv_results"], indent=2, default=str), encoding="utf-8", newline="\n"
    )
    return info


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(), indent=2, default=str))
