"""Composants de l'API testés isolément : limiteur, stockage des corrections, service de modèle."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from api.config import Settings
from api.dummy_model import DummyKeywordModel
from api.feedback import FeedbackStore
from api.model_service import ModelNotReady, ModelService
from api.ratelimit import SlidingWindowLimiter


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_window_slides():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_seconds=60, clock=clock)
    assert limiter.hit("u") == (True, 0)
    assert limiter.hit("u") == (True, 0)
    allowed, retry = limiter.hit("u")
    assert not allowed and retry == 60
    clock.now += 30
    assert limiter.hit("u")[1] == 30
    clock.now += 31
    assert limiter.hit("u") == (True, 0)
    limiter.reset()
    assert limiter.hit("u") == (True, 0)


def test_limiter_disabled():
    limiter = SlidingWindowLimiter(limit=0)
    assert all(limiter.hit("u")[0] for _ in range(1000))


def test_feedback_retention(tmp_path):
    path = tmp_path / "fb.jsonl"
    old = (datetime.now(UTC) - timedelta(days=100)).isoformat()
    recent = (datetime.now(UTC) - timedelta(days=10)).isoformat()
    path.write_text(
        "\n".join(
            [json.dumps({"id": "old", "stored_at": old}), json.dumps({"id": "new", "stored_at": recent}), "corrupted"]
        )
        + "\n"
    )
    store = FeedbackStore(path, retention_days=90)
    assert store.purge() == 2
    assert [json.loads(line)["id"] for line in path.read_text().splitlines()] == ["new"]
    store.add({"text": "x"})
    assert store.count() == 2


def test_feedback_purge_missing_file(tmp_path):
    store = FeedbackStore(tmp_path / "none.jsonl")
    assert store.purge() == 0
    assert store.count() == 0


def test_model_service_not_ready():
    service = ModelService(Settings(model_source="dummy"))
    assert not service.ready
    with pytest.raises(ModelNotReady):
        service.predict(["some complaint text"])


def test_model_service_dummy():
    service = ModelService(Settings(model_source="dummy"))
    loaded = service.load()
    assert service.ready and loaded.classes == sorted(loaded.classes)
    results, version = service.predict(["The wire transfer never arrived", "nothing relevant here"])
    assert version == "dummy-0"
    assert results[0]["label"] == "money_transfer"
    assert abs(sum(c["probability"] for c in results[1]["top3"]) - 3 / 7) < 0.01  # uniforme sans mot-clé


def test_model_service_local_without_info(tmp_path, trained_model):
    import joblib

    path = tmp_path / "m.joblib"
    joblib.dump(trained_model, path)
    loaded = ModelService(Settings(model_source="local", local_model_path=str(path))).load()
    assert loaded.version == "local"
    assert loaded.metrics == {}


def test_dummy_model_interface():
    model = DummyKeywordModel()
    proba = model.predict_proba(["My mortgage escrow is wrong"])
    assert proba.shape == (1, 7)
    assert model.predict(["My mortgage escrow is wrong"])[0] == "mortgage"
