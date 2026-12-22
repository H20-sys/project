"""Fixtures partagées. Les tests n'utilisent jamais les vraies données ni le dossier reports/ du dépôt."""

from __future__ import annotations

import copy
import os
from pathlib import Path

import joblib
import pytest

# Environnement de test, défini avant tout import de l'API ou de MLflow.
os.environ["MLFLOW_DISABLED"] = "1"
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
os.environ.pop("MLFLOW_TRACKING_URI", None)

from fastapi.testclient import TestClient

from api.config import Settings
from api.main import create_app
from api.security import User, create_access_token
from src import download, pipeline
from src.config import load_params

ADMIN = ("admin", "admin-password-123")
USER = ("agent", "agent-password-123")
JWT_SECRET = "test-secret-key-that-is-long-enough-0123456789"  # gitleaks:allow (clé de test)


def make_params(base: dict, root: Path) -> dict:
    """Paramètres du pipeline redirigés vers un dossier temporaire, sur données synthétiques."""
    p = copy.deepcopy(base)
    p["reports_dir"] = str(root / "reports")
    p["download"].update(source="synthetic", output=str(root / "raw.csv"), synthetic_size=1400)
    p["ingest"].update(input=str(root / "raw.csv"), output=str(root / "ingested.parquet"))
    p["clean"].update(input=str(root / "ingested.parquet"), output=str(root / "clean.parquet"))
    p["split"].update(input=str(root / "clean.parquet"), output_dir=str(root / "processed"))
    p["train"].update(
        model="logreg",
        cv_folds=2,
        grid={"clf__C": [1.0, 3.0]},
        n_jobs=1,
        output_dir=str(root / "models"),
        tfidf={"ngram_range": [1, 2], "max_features": 5000, "min_df": 1, "max_df": 1.0, "sublinear_tf": True},
    )
    p["evaluate"].update(min_f1_macro=0.5, latency_samples=20)
    return p


@pytest.fixture(scope="session")
def base_params() -> dict:
    return copy.deepcopy(load_params())


@pytest.fixture
def params(tmp_path, base_params) -> dict:
    return make_params(base_params, tmp_path)


@pytest.fixture(scope="session")
def pipeline_run(tmp_path_factory, base_params):
    """Pipeline complet (5 étapes) exécuté une fois sur des données synthétiques."""
    root = tmp_path_factory.mktemp("pipeline")
    p = make_params(base_params, root)
    download.run(p)
    results = pipeline.run(p)
    return p, root, results


@pytest.fixture(scope="session")
def trained_model(pipeline_run):
    _, root, _ = pipeline_run
    return joblib.load(root / "models" / "model.joblib")


@pytest.fixture(scope="session")
def model_path(pipeline_run) -> Path:
    return pipeline_run[1] / "models" / "model.joblib"


def api_settings(**overrides) -> Settings:
    values = {
        "app_env": "test",
        "jwt_secret_key": JWT_SECRET,
        "admin_username": ADMIN[0],
        "admin_password": ADMIN[1],
        "user_username": USER[0],
        "user_password": USER[1],
        "model_source": "dummy",
        "login_rate_limit_per_minute": 100,
        "cors_origins": ["http://localhost:8501"],
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def make_client(tmp_path):
    """Fabrique de clients de test ; chaque appel crée une application neuve (compteurs remis à zéro)."""
    opened = []

    def factory(raise_server_exceptions: bool = True, **overrides) -> TestClient:
        overrides.setdefault("feedback_path", str(tmp_path / "feedback.jsonl"))
        client = TestClient(create_app(api_settings(**overrides)), raise_server_exceptions=raise_server_exceptions)
        client.__enter__()
        opened.append(client)
        return client

    yield factory
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()


def bearer(
    client: TestClient, role: str = "user", expires_minutes: int | None = None, secret: str | None = None
) -> dict:
    settings = client.app.state.settings
    if secret:
        settings = Settings(**{**settings.__dict__, "jwt_secret_key": secret})
    username = ADMIN[0] if role == "admin" else USER[0]
    token, _ = create_access_token(User(username, role, "x"), settings, expires_minutes)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def user_headers(client) -> dict:
    return bearer(client, "user")


@pytest.fixture
def admin_headers(client) -> dict:
    return bearer(client, "admin")


COMPLAINT = "I was charged a late fee on my credit card even though I paid before the due date."
