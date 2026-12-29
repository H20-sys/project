"""Campagne d'expériences comparables dans MLflow (au moins 10 runs).

Chaque run : mêmes données (train / validation), un modèle et ses hyperparamètres,
F1 macro et exactitude sur la validation, temps d'entraînement, latence,
matrice de confusion en artefact. Le TF-IDF est calculé une fois par configuration.

    python -m src.experiments                 # toutes les configurations
    python -m src.experiments --sample 20000  # sous-échantillon d'entraînement, plus rapide
"""

from __future__ import annotations

import argparse
import json
import logging
import tempfile
import time
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.pipeline import Pipeline

from src import tracking
from src.config import load_params, project_path, reports_dir
from src.evaluate import measure_latency, plot_confusion
from src.features import build_classifier, build_vectorizer

logger = logging.getLogger(__name__)

TFIDF_BIGRAMS = {"ngram_range": [1, 2], "max_features": 200000, "min_df": 3, "max_df": 0.9, "sublinear_tf": True}
TFIDF_UNIGRAMS = {"ngram_range": [1, 1], "max_features": 50000, "min_df": 3, "max_df": 0.9, "sublinear_tf": True}

CONFIGS: list[dict] = [
    {"tfidf": "bigrams", "model": "logreg", "C": 1.0},
    {"tfidf": "bigrams", "model": "logreg", "C": 3.0},
    {"tfidf": "bigrams", "model": "logreg", "C": 10.0},
    {"tfidf": "bigrams", "model": "linearsvc", "C": 0.1},
    {"tfidf": "bigrams", "model": "linearsvc", "C": 0.3},
    {"tfidf": "bigrams", "model": "linearsvc", "C": 1.0},
    {"tfidf": "bigrams", "model": "complement_nb", "alpha": 0.1},
    {"tfidf": "bigrams", "model": "complement_nb", "alpha": 0.3},
    {"tfidf": "unigrams", "model": "logreg", "C": 3.0},
    {"tfidf": "unigrams", "model": "linearsvc", "C": 0.3},
    {"tfidf": "unigrams", "model": "complement_nb", "alpha": 0.3},
    {"tfidf": "bigrams", "model": "linearsvc", "C": 0.3, "class_weight": None},
]
TFIDF = {"bigrams": TFIDF_BIGRAMS, "unigrams": TFIDF_UNIGRAMS}


def run_one(config: dict, vectorizer, x_train, y_train, val_df: pd.DataFrame, params: dict) -> dict:
    seed = params["seed"]
    clf_kwargs = {k: v for k, v in config.items() if k in {"C", "alpha", "class_weight"}}
    clf_kwargs.setdefault("class_weight", "balanced")
    clf = build_classifier(config["model"], seed=seed, max_iter=params["train"]["max_iter"], **clf_kwargs)
    start = time.perf_counter()
    clf.fit(x_train, y_train)
    fit_time = time.perf_counter() - start
    model = Pipeline([("tfidf", vectorizer), ("clf", clf)])
    pred = model.predict(val_df["text"].tolist())
    labels = [str(c) for c in model.classes_]
    metrics = {
        "f1_macro_val": float(f1_score(val_df["label"], pred, average="macro")),
        "accuracy_val": float(accuracy_score(val_df["label"], pred)),
        "fit_time_s": fit_time,
        **measure_latency(model, val_df["text"].tolist(), 100),
    }
    return {"metrics": metrics, "labels": labels, "matrix": confusion_matrix(val_df["label"], pred, labels=labels)}


def run(params: dict | None = None, sample: int | None = None, configs: list[dict] | None = None) -> list[dict]:
    params = params or load_params()
    data_dir = project_path(params["split"]["output_dir"])
    train_df = pd.read_parquet(data_dir / "train.parquet")
    val_df = pd.read_parquet(data_dir / "val.parquet")
    if sample and sample < len(train_df):
        train_df = train_df.groupby("label", group_keys=False).sample(
            frac=sample / len(train_df), random_state=params["seed"]
        )
    configs = configs or CONFIGS
    mlflow = tracking.setup(params["mlflow"]["experiment"])
    tags = {**tracking.run_tags(data_dir / "train.parquet"), "stage": "experiments"}
    results = []
    for tfidf_name in dict.fromkeys(c["tfidf"] for c in configs):
        start = time.perf_counter()
        vectorizer = build_vectorizer(TFIDF[tfidf_name])
        x_train = vectorizer.fit_transform(train_df["text"].tolist())
        vec_time = time.perf_counter() - start
        y_train = train_df["label"].tolist()
        for config in (c for c in configs if c["tfidf"] == tfidf_name):
            name = "-".join(f"{k}={v}" for k, v in config.items())
            with mlflow.start_run(run_name=name):
                mlflow.set_tags(tags)
                mlflow.log_params(
                    {**tracking.flatten(TFIDF[tfidf_name], "tfidf."), **config, "rows_train": len(train_df)}
                )
                out = run_one(config, vectorizer, x_train, y_train, val_df, params)
                out["metrics"]["vectorize_time_s"] = vec_time
                mlflow.log_metrics(out["metrics"])
                with tempfile.TemporaryDirectory() as tmp:
                    png = Path(tmp) / "confusion_matrix_val.png"
                    plot_confusion(out["matrix"], out["labels"], png)
                    mlflow.log_artifact(str(png))
                results.append({"run": name, **out["metrics"]})
                logger.info("%s : F1 macro val %.4f", name, out["metrics"]["f1_macro_val"])
    return sorted(results, key=lambda r: -r["f1_macro_val"])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", type=int, help="taille du sous-échantillon d'entraînement")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    results = run(sample=args.sample)
    out = reports_dir(load_params()) / "experiments.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8", newline="\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
