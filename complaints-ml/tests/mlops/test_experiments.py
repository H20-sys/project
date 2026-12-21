import pytest
from mlflow import MlflowClient

from src import cleaning, download, experiments, ingest, split

pytestmark = pytest.mark.slow


def test_experiments_log_comparable_runs(params, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MLFLOW_DISABLED", "0")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}")
    params["mlflow"]["experiment"] = "test-experiments"
    download.run(params)
    for stage in (ingest, cleaning, split):
        stage.run(params)
    configs = [
        {"tfidf": "unigrams", "model": "logreg", "C": 1.0},
        {"tfidf": "unigrams", "model": "complement_nb", "alpha": 0.3},
    ]
    results = experiments.run(params, sample=600, configs=configs)
    assert len(results) == 2
    assert results[0]["f1_macro_val"] >= results[1]["f1_macro_val"]

    client = MlflowClient()
    experiment = client.get_experiment_by_name("test-experiments")
    runs = client.search_runs([experiment.experiment_id])
    assert len(runs) == 2
    for run in runs:
        assert {"f1_macro_val", "accuracy_val", "fit_time_s", "latency_p95_ms"} <= set(run.data.metrics)
        assert run.data.tags["stage"] == "experiments"
        artifacts = [a.path for a in client.list_artifacts(run.info.run_id)]
        assert "confusion_matrix_val.png" in artifacts
