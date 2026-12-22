"""Parcours de l'interface avec Streamlit AppTest ; l'API est simulée."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ui.api_client import ApiClient, ApiError

APP = str(Path(__file__).resolve().parents[2] / "ui" / "app.py")

PREDICTION = {
    "label": "credit_card",
    "label_fr": "Carte de crédit ou prépayée",
    "confidence": 0.91,
    "top3": [
        {"label": "credit_card", "label_fr": "Carte de crédit ou prépayée", "probability": 0.91},
        {"label": "bank_account", "label_fr": "Compte bancaire", "probability": 0.05},
        {"label": "loan", "label_fr": "Prêt", "probability": 0.02},
    ],
    "model_version": "3",
    "request_id": "r",
}
INFO = {
    "name": "complaint-classifier",
    "version": "3",
    "source": "mlflow",
    "trained_at": "2026-12-23T10:00:00+00:00",
    "metrics": {"f1_macro_test": 0.83},
    "classes": [
        {"label": "credit_card", "label_fr": "Carte de crédit ou prépayée"},
        {"label": "bank_account", "label_fr": "Compte bancaire"},
    ],
}


@pytest.fixture
def fake_api(monkeypatch):
    calls = {"feedback": []}
    monkeypatch.setattr(ApiClient, "login", lambda self, u, p: {"access_token": "secret-token", "role": "user"})
    monkeypatch.setattr(ApiClient, "predict", lambda self, t, text: PREDICTION)
    monkeypatch.setattr(ApiClient, "model_info", lambda self, t: INFO)
    monkeypatch.setattr(ApiClient, "feedback", lambda self, *a: calls["feedback"].append(a) or {"id": "1"})
    return calls


def logged_in(page: str = "Classer une réclamation") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["token"] = "secret-token"
    at.session_state["username"] = "agent"
    at.session_state["role"] = "user"
    at.run()
    at.sidebar.radio(key="page").set_value(page).run()
    return at


def test_login_page_shown_first():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert at.title[0].value == "Classification des réclamations clients"
    assert len(at.text_input) == 2


def test_login_success(fake_api):
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input[0].input("agent")
    at.text_input[1].input("pw")
    at.button[0].click().run()
    assert at.session_state["token"] == "secret-token"
    assert "secret-token" not in str([m.value for m in at.markdown])  # jeton jamais affiché
    assert at.header[0].value == "Classer une réclamation"


def test_login_failure(monkeypatch):
    def refuse(self, u, p):
        raise ApiError(401, "Session expirée ou identifiants incorrects : reconnectez-vous.")

    monkeypatch.setattr(ApiClient, "login", refuse)
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input[0].input("agent")
    at.text_input[1].input("bad")
    at.button[0].click().run()
    assert "identifiants incorrects" in at.error[0].value
    assert "token" not in at.session_state


def test_login_requires_both_fields():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button[0].click().run()
    assert "Saisissez" in at.error[0].value


def test_classify_and_feedback(fake_api):
    at = logged_in()
    at.text_area(key="complaint_text").input("I was charged a late fee on my credit card.").run()
    at.button[0].click().run()
    assert "Carte de crédit ou prépayée" in at.success[0].value
    assert at.metric[0].value == "91%"
    at.selectbox(key="correct_label").set_value("Compte bancaire").run()
    next(b for b in at.button if b.label == "Signaler une mauvaise classe").click().run()
    assert fake_api["feedback"][0][2:4] == ("credit_card", "bank_account")
    assert any("correction est enregistrée" in s.value for s in at.success)


def test_classify_rejects_short_text(fake_api):
    at = logged_in()
    at.text_area(key="complaint_text").input("short").run()
    at.button[0].click().run()
    assert "entre 10 et 5 000" in at.error[0].value


def test_expired_session_returns_to_login(monkeypatch, fake_api):
    def expired(self, t, text):
        raise ApiError(401, "Session expirée ou identifiants incorrects : reconnectez-vous.")

    monkeypatch.setattr(ApiClient, "predict", expired)
    at = logged_in()
    at.text_area(key="complaint_text").input("I was charged a late fee on my credit card.").run()
    at.button[0].click().run()
    assert "token" not in at.session_state
    assert "Session expirée" in at.warning[0].value


def test_rate_limit_message(monkeypatch, fake_api):
    def limited(self, t, text):
        raise ApiError(429, "Trop de requêtes : réessayez dans 30 secondes.")

    monkeypatch.setattr(ApiClient, "predict", limited)
    at = logged_in()
    at.text_area(key="complaint_text").input("I was charged a late fee on my credit card.").run()
    at.button[0].click().run()
    assert "Trop de requêtes" in at.error[0].value


def test_model_page(fake_api):
    at = logged_in("Modèle")
    assert at.header[0].value == "Modèle servi"
    assert at.metric[0].value == "3"


def test_model_page_api_down(monkeypatch, fake_api):
    def down(self, t):
        raise ApiError(None, "API indisponible : le service ne répond pas.")

    monkeypatch.setattr(ApiClient, "model_info", down)
    at = logged_in("Modèle")
    assert "API indisponible" in at.error[0].value


def test_csv_page_waits_for_file(fake_api):
    at = logged_in("Import CSV")
    assert at.header[0].value == "Import CSV"


def test_logout(fake_api):
    at = logged_in()
    next(b for b in at.sidebar.button if b.label == "Se déconnecter").click().run()
    assert "token" not in at.session_state
    assert at.title[0].value == "Classification des réclamations clients"
