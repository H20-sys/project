"""Client HTTP de l'API. Traduit chaque erreur en message français clair pour l'agent.

Le jeton n'est jamais journalisé ni affiché : il ne sort de ce module que dans l'en-tête Authorization.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

MESSAGES = {
    401: "Session expirée ou identifiants incorrects : reconnectez-vous.",
    403: "Accès refusé : votre rôle ne permet pas cette opération.",
    413: "Requête trop volumineuse (1 Mo maximum) : réduisez le nombre de lignes envoyées.",
    422: "Texte invalide : une réclamation doit contenir entre 10 et 5 000 caractères.",
    429: "Trop de requêtes : réessayez dans {retry_after} secondes.",
    503: "Le modèle n'est pas encore chargé : réessayez dans quelques instants.",
}
UNAVAILABLE = (
    "API indisponible : le service de classification ne répond pas. Réessayez plus tard ou prévenez l'administrateur."
)

BATCH_SIZE = 100
MIN_CHARS, MAX_CHARS = 10, 5000


@dataclass
class ApiError(Exception):
    status: int | None
    message: str
    request_id: str | None = None

    def __str__(self) -> str:
        return self.message


def default_base_url() -> str:
    return os.environ.get("API_URL", "http://localhost:8000").rstrip("/")


class ApiClient:
    def __init__(
        self, base_url: str | None = None, timeout: float = 10.0, transport: httpx.BaseTransport | None = None
    ):
        self.base_url = (base_url or default_base_url()).rstrip("/")
        self.timeout = timeout
        self.transport = transport

    def _request(self, method: str, path: str, token: str | None = None, **kwargs) -> dict:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            with httpx.Client(base_url=self.base_url, timeout=self.timeout, transport=self.transport) as client:
                response = client.request(method, path, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise ApiError(None, UNAVAILABLE) from exc
        if response.status_code >= 400:
            raise self._error(response)
        return response.json()

    @staticmethod
    def _error(response: httpx.Response) -> ApiError:
        try:
            body = response.json()
        except ValueError:
            body = {}
        status = response.status_code
        if status in MESSAGES:
            message = MESSAGES[status].format(retry_after=response.headers.get("Retry-After", "60"))
        elif status >= 500:
            message = UNAVAILABLE
        else:
            message = body.get("message") or f"Erreur inattendue de l'API (code {status})."
        return ApiError(status, message, body.get("request_id"))

    def login(self, username: str, password: str) -> dict:
        return self._request("POST", "/v1/auth/token", data={"username": username, "password": password})

    def predict(self, token: str, text: str) -> dict:
        return self._request("POST", "/v1/predict", token, json={"text": text})

    def predict_batch(self, token: str, texts: list[str]) -> dict:
        return self._request("POST", "/v1/predict/batch", token, json={"texts": texts})

    def model_info(self, token: str) -> dict:
        return self._request("GET", "/v1/model/info", token)

    def feedback(self, token: str, text: str, predicted: str, correct: str, version: str | None) -> dict:
        payload = {"text": text, "predicted_label": predicted, "correct_label": correct, "model_version": version}
        return self._request("POST", "/v1/feedback", token, json=payload)


def is_valid_text(text: object) -> bool:
    return isinstance(text, str) and MIN_CHARS <= len(text.strip()) <= MAX_CHARS
