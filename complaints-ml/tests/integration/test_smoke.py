"""Test d'intégration sur la stack Docker démarrée (CI, job « integration »).

Ignoré sauf si SMOKE_BASE_URL est défini, par exemple : SMOKE_BASE_URL=https://localhost pytest tests/integration
"""

import os

import httpx
import pytest

BASE = os.environ.get("SMOKE_BASE_URL")
pytestmark = pytest.mark.skipif(not BASE, reason="SMOKE_BASE_URL non défini : stack non démarrée")


@pytest.fixture(scope="module")
def api():
    with httpx.Client(base_url=f"{BASE}/api", verify=False, timeout=15) as client:  # noqa: S501 - certificat auto-signé de test
        yield client


@pytest.fixture(scope="module")
def headers(api):
    response = api.post(
        "/v1/auth/token",
        data={"username": os.environ["USER_USERNAME"], "password": os.environ["USER_PASSWORD"]},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_probes(api):
    assert api.get("/health").status_code == 200
    assert api.get("/ready").status_code == 200


def test_prediction_through_nginx(api, headers):
    response = api.post(
        "/v1/predict", json={"text": "My mortgage servicer lost my loan modification documents."}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["label"] == "mortgage"
    assert response.headers["x-request-id"]


def test_security_through_nginx(api, headers):
    assert api.post("/v1/predict", json={"text": "My card was charged twice."}).status_code == 401
    assert api.post("/v1/admin/reload", headers=headers).status_code == 403
    big = api.post("/v1/predict", content=b"x" * 2_000_000, headers={**headers, "Content-Type": "application/json"})
    assert big.status_code == 413


def test_ui_served():
    response = httpx.get(f"{BASE}/", verify=False, timeout=15)  # noqa: S501
    assert response.status_code == 200
