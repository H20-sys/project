"""Pipeline complet sur données synthétiques : chaque étape produit ses sorties."""

import json

import numpy as np
import pandas as pd

from src import eda, evaluate, tracking
from src.evaluate import compute_metrics, measure_latency, top_confusions


def test_pipeline_outputs(pipeline_run):
    _params, root, results = pipeline_run
    for name in ("train", "val", "test"):
        assert (root / "processed" / f"{name}.parquet").exists()
    assert (root / "models" / "model.joblib").exists()
    info = json.loads((root / "models" / "model_info.json").read_text())
    assert info["model"] == "logreg"
    assert "mlflow" not in info  # MLflow désactivé pendant les tests
    evaluation = json.loads((root / "models" / "evaluation.json").read_text())
    assert evaluation["test_metrics"]["f1_macro"] > 0.8
    assert evaluation["registered"] is None
    reports = root / "reports"
    for name in (
        "ingest_stats",
        "clean_stats",
        "split_stats",
        "train",
        "metrics",
        "per_class",
        "confusion_matrix",
        "errors",
    ):
        assert (reports / f"{name}.json").exists(), name
    assert (reports / "confusion_matrix.png").stat().st_size > 0
    metrics = results["evaluate"]
    assert metrics["f1_macro"] > 0.8
    assert metrics["passes_min_threshold"] is True
    assert metrics["latency_p95_ms"] < 300


def test_text_outputs_use_lf_line_endings(pipeline_run):
    # DVC compare des empreintes MD5 : une sortie en CRLF sous Windows et en LF sous Linux
    # ferait passer le pipeline pour modifié d'une machine à l'autre.
    _params, root, _ = pipeline_run
    outputs = [*(root / "reports").glob("*.json"), *(root / "models").glob("*.json"), root / "raw.csv"]
    assert len(outputs) > 8
    for path in outputs:
        assert b"\r\n" not in path.read_bytes(), path.name


def test_train_report_has_cv_results(pipeline_run):
    _, root, results = pipeline_run
    cv = json.loads((root / "reports" / "cv_results.json").read_text())
    assert len(cv) == 2  # grille de 2 valeurs de C
    assert results["train"]["best_params"]


def test_compute_metrics_and_confusions():
    y_true = ["a", "a", "b", "b"]
    y_pred = ["a", "b", "b", "b"]
    metrics = compute_metrics(y_true, y_pred, ["a", "b"])
    assert metrics["accuracy"] == 0.75
    df = pd.DataFrame({"label": y_true, "pred": y_pred, "text": ["t1", "t2", "t3", "t4"]})
    confusions = top_confusions(df)
    assert confusions == [{"true": "a", "pred": "b", "count": 1, "examples": ["t2"]}]


def test_measure_latency(trained_model):
    latency = measure_latency(trained_model, ["my card was charged twice"] * 5, n=5)
    assert 0 < latency["latency_p50_ms"] <= latency["latency_p95_ms"]


def test_evaluate_flags_threshold(pipeline_run, trained_model):
    params, root, _ = pipeline_run
    strict = {**params, "evaluate": {**params["evaluate"], "min_f1_macro": 1.01, "target_f1_macro": 1.01}}
    result = evaluate.evaluate(trained_model, pd.read_parquet(root / "processed" / "test.parquet"), strict)
    assert result["metrics"]["passes_min_threshold"] is False
    assert np.asarray(result["confusion_matrix"]).sum() == result["rows_test"]


def test_eda(pipeline_run):
    params, root, _ = pipeline_run
    summary = eda.run(params)
    assert summary["rows"] == 1400
    assert (root / "reports" / "eda" / "classes.png").exists()


def test_tracking_helpers(tmp_path, monkeypatch):
    assert tracking.flatten({"a": {"b": 1, "c": {"d": 2}}, "e": 3}) == {"a.b": 1, "a.c.d": 2, "e": 3}
    file = tmp_path / "f.txt"
    file.write_text("abc")
    assert tracking.file_md5(file) == "900150983cd24fb0d6963f7d28e17f72"
    dvc = tmp_path / "raw.csv.dvc"
    dvc.write_text("outs:\n- md5: 1234abcd\n  path: raw.csv\n")
    assert tracking.dvc_data_version(str(dvc)) == "1234abcd"
    assert tracking.dvc_data_version(str(tmp_path / "absent.dvc")) == "untracked"
    assert isinstance(tracking.git_commit(), str)
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")
    assert tracking.tracking_uri() == "http://mlflow:5000"
    monkeypatch.delenv("MLFLOW_TRACKING_URI")
    assert tracking.tracking_uri().startswith("sqlite:///")
    monkeypatch.setenv("MLFLOW_DISABLED", "0")
    assert tracking.tracking_enabled()
