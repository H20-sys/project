"""Cycle de vie complet dans un MLflow local (SQLite temporaire) :
entraînement -> enregistrement (challenger) -> porte de qualité -> champion -> rechargement API -> retour arrière.
"""

import pytest
from mlflow import MlflowClient

from api.config import Settings
from api.model_service import ModelService
from src import cleaning, download, evaluate, ingest, registry, split, train

pytestmark = pytest.mark.slow


@pytest.fixture
def mlflow_params(params, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # les artefacts MLflow (./mlruns) restent dans le dossier temporaire
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    monkeypatch.setenv("MLFLOW_DISABLED", "0")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    params["mlflow"].update(experiment="test-experiment", model_name="test-classifier")
    params["quality"]["min_golden_accuracy"] = 0.0  # modèle synthétique : on teste la mécanique
    download.run(params)
    for stage in (ingest, cleaning, split):
        stage.run(params)
    return params, uri


def train_and_register(params) -> str:
    info = train.run(params)
    evaluate.run(params)
    assert info["mlflow"]["run_id"]
    return registry.status(params)[-1]["version"]


def test_full_lifecycle(mlflow_params):
    params, uri = mlflow_params
    name = params["mlflow"]["model_name"]

    v1 = train_and_register(params)
    status = registry.status(params)
    assert status[0]["aliases"] == ["challenger"]
    assert float(status[0]["f1_macro_test"]) > 0.5

    result = registry.promote(params=params)
    assert result["promoted"], result
    assert result["quality"]["passed"]
    assert registry.promote(params=params)["reason"] == "Cette version est déjà champion."

    # L'API charge models:/<nom>@champion depuis MLflow.
    service = ModelService(Settings(model_source="mlflow", mlflow_tracking_uri=uri, model_name=name))
    loaded = service.load()
    assert loaded.version == v1
    assert "f1_macro_test" in loaded.metrics
    results, version = service.predict(["The debt collector keeps calling me at work about a debt."])
    assert version == v1 and len(results[0]["top3"]) == 3

    # Deuxième modèle : il ne remplace le champion que s'il fait mieux.
    params["train"]["grid"] = {"clf__C": [0.5]}
    v2 = train_and_register(params)
    client = MlflowClient()
    client.set_model_version_tag(name, v1, "f1_macro_test", "0.1000")
    promoted = registry.promote(version=v2, params=params)
    assert promoted["promoted"] and promoted["previous_champion"] == v1
    assert service.load().version == v2

    # Retour arrière vers le champion précédent, puis vers une version explicite.
    assert registry.rollback(params=params) == {"from": v2, "to": v1}
    assert str(client.get_model_version_by_alias(name, "champion").version) == v1
    assert registry.rollback(to_version=v2, params=params)["to"] == v2


def test_promote_refuses_failing_gate(mlflow_params):
    params, _ = mlflow_params
    train_and_register(params)
    params["evaluate"]["min_f1_macro"] = 1.01
    result = registry.promote(params=params)
    assert not result["promoted"]
    assert "Porte de qualité échouée" in result["reason"]


def test_promote_without_candidate(mlflow_params):
    params, _ = mlflow_params
    with pytest.raises(SystemExit):
        registry.promote(params=params)


def test_rollback_without_previous(mlflow_params):
    params, _ = mlflow_params
    with pytest.raises(SystemExit):
        registry.rollback(params=params)


def test_registry_cli(mlflow_params, capsys, monkeypatch):
    params, _ = mlflow_params
    train_and_register(params)
    monkeypatch.setattr(registry, "load_params", lambda: params)
    assert registry.main(["status"]) == 0
    assert registry.main(["promote"]) == 0
    assert registry.main(["promote"]) == 0  # déjà champion : pas une erreur
    assert "champion" in capsys.readouterr().out
