"""Routes fonctionnelles : prédiction, lots, informations du modèle, feedback, sondes."""

import json
import logging

import pytest

from src.labels import CLASSES
from tests.conftest import COMPLAINT, bearer


def test_health_and_ready(client):
    assert client.get("/health").json() == {"status": "ok"}
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "model_version": "dummy-0"}


def test_ready_is_503_when_model_missing(make_client, tmp_path):
    client = make_client(model_source="local", local_model_path=str(tmp_path / "absent.joblib"))
    assert client.get("/health").status_code == 200
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"
    headers = bearer(client, "user")
    assert client.post("/v1/predict", json={"text": COMPLAINT}, headers=headers).status_code == 503
    assert client.get("/v1/model/info", headers=headers).status_code == 503


def test_reload_failure_keeps_503(make_client, tmp_path):
    client = make_client(model_source="local", local_model_path=str(tmp_path / "absent.joblib"))
    response = client.post("/v1/admin/reload", headers=bearer(client, "admin"))
    assert response.status_code == 503


def test_predict(client, user_headers):
    response = client.post("/v1/predict", json={"text": COMPLAINT}, headers=user_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "credit_card"
    assert body["label_fr"] == "Carte de crédit ou prépayée"
    assert len(body["top3"]) == 3
    probabilities = [c["probability"] for c in body["top3"]]
    assert probabilities == sorted(probabilities, reverse=True)
    assert body["confidence"] == body["top3"][0]["probability"]
    assert body["model_version"] == "dummy-0"
    assert body["request_id"] == response.headers["x-request-id"]


def test_request_id_is_propagated(client, user_headers):
    response = client.post(
        "/v1/predict", json={"text": COMPLAINT}, headers={**user_headers, "X-Request-ID": "trace-12345678"}
    )
    assert response.headers["x-request-id"] == "trace-12345678"
    assert response.json()["request_id"] == "trace-12345678"


@pytest.mark.parametrize("text", ["zqxw vbn", "   zqxwvbn   ", "zq" * 2501])
def test_predict_validates_length(client, user_headers, text):
    response = client.post("/v1/predict", json={"text": text}, headers=user_headers)
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"][0]["field"] == "body.text"
    assert text.strip() not in json.dumps(body)  # la valeur reçue n'est jamais renvoyée


def test_predict_rejects_wrong_type(client, user_headers):
    assert client.post("/v1/predict", json={"text": 123}, headers=user_headers).status_code == 422
    assert client.post("/v1/predict", content=b"not json", headers=user_headers).status_code == 422


def test_batch(client, user_headers):
    texts = [COMPLAINT, "My mortgage servicer misapplied my escrow payment again."]
    response = client.post("/v1/predict/batch", json={"texts": texts}, headers=user_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert [r["label"] for r in body["results"]] == ["credit_card", "mortgage"]


@pytest.mark.parametrize("texts", [[], [COMPLAINT] * 101, [COMPLAINT, "short"]])
def test_batch_validation(client, user_headers, texts):
    assert client.post("/v1/predict/batch", json={"texts": texts}, headers=user_headers).status_code == 422


def test_model_info(client, user_headers):
    body = client.get("/v1/model/info", headers=user_headers).json()
    assert body["version"] == "dummy-0"
    assert body["source"] == "dummy"
    assert [c["label"] for c in body["classes"]] == CLASSES


def test_feedback_is_stored(client, user_headers, tmp_path):
    payload = {
        "text": COMPLAINT,
        "predicted_label": "bank_account",
        "correct_label": "credit_card",
        "model_version": "dummy-0",
    }
    response = client.post("/v1/feedback", json=payload, headers=user_headers)
    assert response.status_code == 201
    lines = (tmp_path / "feedback.jsonl").read_text(encoding="utf-8").splitlines()
    stored = json.loads(lines[0])
    assert stored["id"] == response.json()["id"]
    assert stored["correct_label"] == "credit_card"
    assert stored["username"] == "agent"


def test_feedback_rejects_unknown_class(client, user_headers):
    payload = {"text": COMPLAINT, "predicted_label": "credit_card", "correct_label": "pizza"}
    response = client.post("/v1/feedback", json=payload, headers=user_headers)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_local_model_source(make_client, model_path):
    client = make_client(model_source="local", local_model_path=str(model_path))
    headers = bearer(client, "user")
    info = client.get("/v1/model/info", headers=headers).json()
    assert info["source"] == "local"
    assert "f1_macro_test" in info["metrics"]
    body = client.post(
        "/v1/predict", json={"text": "The debt collector keeps calling me about this debt."}, headers=headers
    ).json()
    assert body["label"] == "debt_collection"


def test_unknown_route_and_method_are_normalized(client):
    assert client.get("/nope").json()["code"] == "NOT_FOUND"
    response = client.get("/v1/predict")
    assert response.status_code == 405
    assert response.json()["code"] == "METHOD_NOT_ALLOWED"


def test_internal_error_is_normalized_and_hides_details(make_client, monkeypatch):
    client = make_client(raise_server_exceptions=False)

    def boom(texts):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(client.app.state.model, "predict", boom)
    response = client.post("/v1/predict", json={"text": COMPLAINT}, headers=bearer(client, "user"))
    assert response.status_code == 500
    body = response.json()
    assert body["code"] == "INTERNAL_ERROR"
    assert "secret" not in json.dumps(body)


def test_complaint_text_never_logged(client, user_headers, caplog):
    secret_text = "My unique complaint about account number SECRET-9876 at the bank branch."
    with caplog.at_level(logging.DEBUG):
        client.post("/v1/predict", json={"text": secret_text}, headers=user_headers)
        client.post("/v1/predict", json={"text": "short"}, headers=user_headers)
    access = [r for r in caplog.records if r.name == "api.access"]
    assert len(access) == 2
    from api.logging_config import JSONFormatter

    formatter = JSONFormatter()
    output = "\n".join(formatter.format(r) for r in caplog.records)
    assert "SECRET-9876" not in output
    assert user_headers["Authorization"].split()[1] not in output
    first = json.loads(formatter.format(access[0]))
    assert {"request_id", "method", "path", "status", "duration_ms"} <= set(first)


def test_json_formatter_drops_forbidden_fields():
    from api.logging_config import JSONFormatter

    record = logging.LogRecord("x", logging.INFO, __file__, 1, "msg", None, None)
    record.text = "complaint text"
    record.password = "pw"
    record.path = "/v1/predict"
    out = json.loads(JSONFormatter().format(record))
    assert "text" not in out and "password" not in out
    assert out["path"] == "/v1/predict"
