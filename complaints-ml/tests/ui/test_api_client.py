import httpx
import pandas as pd
import pytest

from ui.api_client import UNAVAILABLE, ApiClient, ApiError, is_valid_text
from ui.batch import INVALID, classify_frame, read_csv, text_columns


def client_for(handler) -> ApiClient:
    return ApiClient("http://api.test", transport=httpx.MockTransport(handler))


def test_login_and_predict_send_expected_requests():
    seen = []

    def handler(request: httpx.Request):
        seen.append(request)
        if request.url.path == "/v1/auth/token":
            return httpx.Response(200, json={"access_token": "tok", "role": "user"})
        return httpx.Response(200, json={"label": "loan"})

    api = client_for(handler)
    assert api.login("agent", "pw")["access_token"] == "tok"
    assert api.predict("tok", "some complaint text")["label"] == "loan"
    assert b"username=agent" in seen[0].content
    assert seen[1].headers["authorization"] == "Bearer tok"


@pytest.mark.parametrize(
    ("status", "fragment"),
    [
        (401, "reconnectez-vous"),
        (403, "rôle"),
        (413, "volumineuse"),
        (422, "10 et 5 000"),
        (503, "pas encore chargé"),
        (500, "indisponible"),
    ],
)
def test_errors_are_translated(status, fragment):
    api = client_for(lambda r: httpx.Response(status, json={"code": "X", "message": "m", "request_id": "rid"}))
    with pytest.raises(ApiError) as info:
        api.model_info("tok")
    assert fragment in info.value.message
    assert info.value.status == status


def test_429_mentions_retry_after():
    api = client_for(lambda r: httpx.Response(429, headers={"Retry-After": "17"}, json={}))
    with pytest.raises(ApiError, match="17 secondes"):
        api.predict("tok", "some complaint text")


def test_other_error_uses_api_message():
    api = client_for(lambda r: httpx.Response(404, json={"message": "Introuvable."}))
    with pytest.raises(ApiError, match="Introuvable"):
        api.model_info("tok")
    api = client_for(lambda r: httpx.Response(409, text="not json"))
    with pytest.raises(ApiError, match="409"):
        api.model_info("tok")


def test_connection_error_means_unavailable():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(ApiError) as info:
        client_for(handler).login("a", "b")
    assert info.value.message == UNAVAILABLE and info.value.status is None
    assert str(info.value) == UNAVAILABLE


def test_feedback_and_batch_payloads():
    bodies = []

    def handler(request):
        bodies.append(request.content)
        return httpx.Response(200, json={"ok": True})

    api = client_for(handler)
    api.feedback("tok", "text of complaint", "loan", "mortgage", "3")
    api.predict_batch("tok", ["a" * 20])
    assert b'"correct_label":"mortgage"' in bodies[0].replace(b" ", b"")
    assert b'"texts"' in bodies[1]


def test_is_valid_text():
    assert is_valid_text("a valid complaint")
    assert not is_valid_text("short")
    assert not is_valid_text(None)
    assert not is_valid_text("a" * 5001)


def test_read_csv_detects_separator_and_encoding():
    df = read_csv("id;texte\n1;Réclamation sur ma carte\n".encode("latin-1"))
    assert list(df.columns) == ["id", "texte"]
    assert text_columns(df) == ["texte"]
    assert text_columns(pd.DataFrame({"n": [1]})) == ["n"]


def test_classify_frame_batches_and_skips_invalid():
    calls = []

    class FakeApi:
        def predict_batch(self, token, texts):
            calls.append(len(texts))
            return {"results": [{"label": "loan", "label_fr": "Prêt", "confidence": 0.9} for _ in texts]}

    df = pd.DataFrame({"text": ["a valid complaint text"] * 150 + ["short", None]})
    progress = []
    out = classify_frame(df, "text", "tok", FakeApi(), on_progress=progress.append)
    assert calls == [100, 50]
    assert (out["classe"] == "loan").sum() == 150
    assert (out["classe"] == INVALID).sum() == 2
    assert progress[-1] == 1.0
