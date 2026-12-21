"""Sécurité : 401 sans jeton ou avec jeton expiré, 403 pour un rôle insuffisant, 429 au-delà de 60 req/min."""

import pytest

from tests.conftest import ADMIN, COMPLAINT, USER, bearer


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["code"] == code
    assert body["message"]
    assert body["request_id"] == response.headers["x-request-id"]


@pytest.mark.parametrize(("credentials", "role"), [(USER, "user"), (ADMIN, "admin")])
def test_login_returns_token(client, credentials, role):
    response = client.post("/v1/auth/token", data={"username": credentials[0], "password": credentials[1]})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 30 * 60
    assert body["role"] == role
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/v1/model/info", headers=headers).status_code == 200


@pytest.mark.parametrize(("username", "password"), [(USER[0], "wrong-password"), ("ghost", "whatever-pass")])
def test_login_rejects_bad_credentials(client, username, password):
    response = client.post("/v1/auth/token", data={"username": username, "password": password})
    assert_error(response, 401, "UNAUTHORIZED")


def test_login_requires_fields(client):
    assert_error(client.post("/v1/auth/token", data={"username": "x"}), 422, "VALIDATION_ERROR")


def test_login_attempts_are_limited(make_client):
    client = make_client(login_rate_limit_per_minute=3)
    for _ in range(3):
        client.post("/v1/auth/token", data={"username": USER[0], "password": "bad"})
    response = client.post("/v1/auth/token", data={"username": USER[0], "password": USER[1]})
    assert_error(response, 429, "RATE_LIMITED")
    assert int(response.headers["retry-after"]) >= 1


def test_missing_token_is_401(client):
    response = client.post("/v1/predict", json={"text": COMPLAINT})
    assert_error(response, 401, "UNAUTHORIZED")
    assert response.headers["www-authenticate"] == "Bearer"


def test_unauthenticated_invalid_body_is_401_not_422(client):
    assert client.post("/v1/predict", json={"text": "x"}).status_code == 401


def test_malformed_token_is_401(client):
    response = client.get("/v1/model/info", headers={"Authorization": "Bearer not-a-jwt"})
    assert_error(response, 401, "UNAUTHORIZED")


def test_expired_token_is_401(client):
    response = client.get("/v1/model/info", headers=bearer(client, "user", expires_minutes=-1))
    assert_error(response, 401, "UNAUTHORIZED")
    assert response.json()["message"] == "Jeton expiré."


def test_token_signed_with_other_key_is_401(client):
    headers = bearer(client, "user", secret="another-secret-key-of-sufficient-length-42")
    assert_error(client.get("/v1/model/info", headers=headers), 401, "UNAUTHORIZED")


def test_unsigned_token_alg_none_is_401(client):
    import jwt

    token = jwt.encode({"sub": USER[0], "role": "admin", "iss": "complaints-api"}, key="", algorithm="none")
    response = client.get("/v1/model/info", headers={"Authorization": f"Bearer {token}"})
    assert_error(response, 401, "UNAUTHORIZED")


def test_token_from_other_issuer_is_401(client):
    import time

    import jwt

    now = int(time.time())
    claims = {"sub": USER[0], "role": "user", "iss": "someone-else", "iat": now, "exp": now + 600}
    token = jwt.encode(claims, client.app.state.settings.jwt_secret_key, algorithm="HS256")
    response = client.get("/v1/model/info", headers={"Authorization": f"Bearer {token}"})
    assert_error(response, 401, "UNAUTHORIZED")


def test_unknown_input_field_is_rejected(client, user_headers):
    response = client.post("/v1/predict", headers=user_headers, json={"text": COMPLAINT, "role": "admin"})
    assert_error(response, 422, "VALIDATION_ERROR")


def test_token_with_forged_role_is_401(client):
    # Jeton valide pour « agent », mais qui prétend au rôle admin.
    from api.security import User, create_access_token

    token, _ = create_access_token(User(USER[0], "admin", "x"), client.app.state.settings)
    response = client.post("/v1/admin/reload", headers={"Authorization": f"Bearer {token}"})
    assert_error(response, 401, "UNAUTHORIZED")


def test_user_role_cannot_reach_admin_routes(client, user_headers):
    assert_error(client.post("/v1/admin/reload", headers=user_headers), 403, "FORBIDDEN")


def test_admin_can_reload(client, admin_headers):
    response = client.post("/v1/admin/reload", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "reloaded"
    assert body["previous_version"] == "dummy-0"
    assert body["model"]["version"] == "dummy-0"


def test_admin_can_use_user_routes(client, admin_headers):
    assert client.post("/v1/predict", json={"text": COMPLAINT}, headers=admin_headers).status_code == 200


def test_61st_request_gets_429(client, user_headers):
    for i in range(60):
        assert client.get("/v1/model/info", headers=user_headers).status_code == 200, i
    response = client.get("/v1/model/info", headers=user_headers)
    assert_error(response, 429, "RATE_LIMITED")
    assert 1 <= int(response.headers["retry-after"]) <= 60


def test_rate_limit_is_per_user(client, user_headers, admin_headers):
    for _ in range(60):
        client.get("/v1/model/info", headers=user_headers)
    assert client.get("/v1/model/info", headers=user_headers).status_code == 429
    assert client.get("/v1/model/info", headers=admin_headers).status_code == 200


def test_body_over_1mb_is_413(client, user_headers):
    response = client.post(
        "/v1/predict",
        content=b'{"text": "' + b"a" * 1_100_000 + b'"}',
        headers={**user_headers, "Content-Type": "application/json"},
    )
    assert_error(response, 413, "PAYLOAD_TOO_LARGE")


def test_chunked_body_over_limit_is_413(make_client):
    client = make_client(max_body_bytes=100)
    headers = bearer(client, "user")

    def chunks():
        yield b'{"text": "'
        yield b"a" * 200
        yield b'"}'

    response = client.post("/v1/predict", content=chunks(), headers={**headers, "Content-Type": "application/json"})
    assert response.status_code == 413


def test_chunked_body_under_limit_is_accepted(make_client):
    client = make_client(max_body_bytes=10_000)
    headers = bearer(client, "user")

    def chunks():
        yield b'{"text": "'
        yield COMPLAINT.encode()
        yield b'"}'

    response = client.post("/v1/predict", content=chunks(), headers={**headers, "Content-Type": "application/json"})
    assert response.status_code == 200


def test_invalid_content_length_is_rejected(client):
    response = client.post("/v1/predict", content=b"{}", headers={"Content-Length": "abc"})
    assert response.status_code in (400, 413)


def test_cors_allows_ui_origin(client):
    response = client.options(
        "/v1/predict",
        headers={"Origin": "http://localhost:8501", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:8501"


def test_cors_rejects_other_origin(client):
    response = client.options(
        "/v1/predict",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
    simple = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in simple.headers


def test_settings_validation():
    from api.config import Settings

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        Settings(jwt_secret_key="short", admin_password="a", user_password="b").validate()
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        Settings(jwt_secret_key="k" * 40).validate()
    with pytest.raises(RuntimeError, match="MODEL_SOURCE"):
        Settings(jwt_secret_key="k" * 40, admin_password="a", user_password="b", model_source="s3").validate()
    with pytest.raises(RuntimeError, match="production"):
        Settings(
            jwt_secret_key="k" * 40, admin_password="a", user_password="b", app_env="prod", model_source="dummy"
        ).validate()


def test_settings_from_env(monkeypatch):
    from api.config import Settings

    monkeypatch.setenv("CORS_ORIGINS", "https://a.example, https://b.example")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "5")
    settings = Settings.from_env()
    assert settings.cors_origins == ["https://a.example", "https://b.example"]
    assert settings.rate_limit_per_minute == 5


def test_password_hashing():
    from api.security import hash_password, verify_password

    hashed = hash_password("s3cret-password")
    assert hashed.startswith("$argon2")
    assert verify_password(hashed, "s3cret-password")
    assert not verify_password(hashed, "wrong")
    assert not verify_password("not-a-hash", "s3cret-password")
