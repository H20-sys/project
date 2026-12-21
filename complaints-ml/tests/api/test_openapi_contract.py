"""Conformité au contrat : docs/openapi.json versionné doit correspondre à l'API réelle."""

import json

from api.export_openapi import DEFAULT_PATH, main, render

MUST_ROUTES = {
    ("post", "/v1/auth/token"),
    ("post", "/v1/predict"),
    ("get", "/v1/model/info"),
    ("get", "/health"),
    ("get", "/ready"),
}
SHOULD_ROUTES = {("post", "/v1/predict/batch"), ("post", "/v1/admin/reload"), ("post", "/v1/feedback")}


def test_committed_contract_is_up_to_date():
    assert DEFAULT_PATH.exists(), "lancer : python -m api.export_openapi"
    assert DEFAULT_PATH.read_text(encoding="utf-8") == render(), "contrat périmé : python -m api.export_openapi"


def test_contract_lists_all_routes():
    spec = json.loads(render())
    routes = {(method, path) for path, ops in spec["paths"].items() for method in ops}
    assert routes >= MUST_ROUTES | SHOULD_ROUTES
    assert spec["openapi"].startswith("3.")


def test_every_route_is_documented():
    spec = json.loads(render())
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            assert op.get("summary"), f"{method} {path} sans résumé"
            assert "200" in op["responses"] or "201" in op["responses"]
            if path.startswith("/v1/") and path != "/v1/auth/token":
                for status in ("401", "429"):
                    assert status in op["responses"], f"{method} {path} : {status} non documenté"
                    assert op["responses"][status]["content"]["application/json"]["example"]["code"]


def test_request_examples_present():
    spec = json.loads(render())
    schemas = spec["components"]["schemas"]
    for name in ("PredictRequest", "BatchPredictRequest", "FeedbackRequest"):
        assert schemas[name].get("examples"), name


def test_docs_pages_served(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    assert client.get("/openapi.json").json()["info"]["title"].startswith("API de classification")


def test_export_writes_file(tmp_path, capsys):
    target = tmp_path / "openapi.json"
    main([str(target)])
    assert json.loads(target.read_text(encoding="utf-8"))["paths"]
    assert "Contrat OpenAPI" in capsys.readouterr().out
