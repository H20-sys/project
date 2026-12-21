"""Application FastAPI : routes /v1, documentation OpenAPI (Swagger UI /docs, ReDoc /redoc).

Lancement : uvicorn api.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm

from api import __version__, errors
from api.config import Settings
from api.errors import APIError
from api.feedback import FeedbackStore
from api.logging_config import configure as configure_logging
from api.middleware import BodySizeLimitMiddleware, RequestContextMiddleware
from api.model_service import ModelNotReady, ModelService
from api.ratelimit import SlidingWindowLimiter
from api.schemas import (
    BatchPredictRequest,
    BatchPredictResponse,
    ErrorResponse,
    FeedbackRequest,
    FeedbackResponse,
    HealthResponse,
    ModelInfo,
    PredictRequest,
    PredictResponse,
    ReadyResponse,
    ReloadResponse,
    TokenResponse,
)
from api.security import User, UserStore, create_access_token, require_admin, require_user

logger = logging.getLogger("api")

DESCRIPTION = """
Classe automatiquement une réclamation client (texte libre, en anglais) dans l'une
des 7 catégories de produit financier, et renvoie les 3 classes les plus probables.

**Authentification** : obtenir un jeton avec `POST /v1/auth/token` (identifiant et
mot de passe), puis l'envoyer dans l'en-tête `Authorization: Bearer <jeton>`.
Le jeton expire après 30 minutes.

**Limites** : 60 requêtes par minute et par utilisateur (429 au-delà), corps de
requête limité à 1 Mo (413), texte de 10 à 5 000 caractères (422).

Toutes les erreurs ont la forme `{"code", "message", "request_id"}`.
"""

TAGS = [
    {"name": "Authentification", "description": "Obtention du jeton JWT."},
    {"name": "Prédiction", "description": "Classement des réclamations (rôle user ou admin)."},
    {"name": "Modèle", "description": "Informations sur le modèle servi."},
    {"name": "Administration", "description": "Opérations réservées au rôle admin."},
    {"name": "Supervision", "description": "Sondes de vie et de disponibilité, sans authentification."},
]


def _err(description: str, code: str, message: str) -> dict:
    return {
        "model": ErrorResponse,
        "description": description,
        "content": {
            "application/json": {"example": {"code": code, "message": message, "request_id": "3f2b9c1e8d7a4b6c"}}
        },
    }


E401 = {401: _err("Jeton absent, invalide ou expiré.", "UNAUTHORIZED", "Jeton expiré.")}
E403 = {403: _err("Rôle insuffisant.", "FORBIDDEN", "Rôle insuffisant pour cette opération.")}
E413 = {
    413: _err("Corps de requête supérieur à 1 Mo.", "PAYLOAD_TOO_LARGE", "Corps de requête limité à 1048576 octets.")
}
E422 = {422: _err("Entrée invalide (texte de 10 à 5 000 caractères).", "VALIDATION_ERROR", "Requête invalide.")}
E429 = {429: _err("Plus de 60 requêtes par minute.", "RATE_LIMITED", "Limite de 60 requêtes par minute atteinte.")}
E503 = {503: _err("Modèle non chargé.", "SERVICE_UNAVAILABLE", "Modèle non chargé.")}


def _model_or_503(request: Request):
    try:
        return request.app.state.model.current
    except ModelNotReady as exc:
        raise APIError(503, "Modèle non chargé.") from exc


def build_router() -> APIRouter:
    router = APIRouter()

    @router.get("/health", response_model=HealthResponse, tags=["Supervision"], summary="L'API répond (liveness)")
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @router.get(
        "/ready",
        response_model=ReadyResponse,
        tags=["Supervision"],
        summary="Le modèle est chargé (readiness)",
        responses=E503,
    )
    def ready(request: Request) -> ReadyResponse:
        return ReadyResponse(status="ready", model_version=_model_or_503(request).version)

    @router.post(
        "/v1/auth/token",
        response_model=TokenResponse,
        tags=["Authentification"],
        summary="Obtenir un jeton JWT",
        description="Formulaire OAuth2 (`application/x-www-form-urlencoded`) : champs `username` et `password`.",
        responses={**E401, **E422, **E429},
    )
    def login(request: Request, form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> TokenResponse:
        client_ip = request.client.host if request.client else "unknown"
        allowed, retry_after = request.app.state.login_limiter.hit(f"{client_ip}:{form.username}")
        if not allowed:
            raise APIError(429, "Trop de tentatives de connexion.", headers={"Retry-After": str(retry_after)})
        user = request.app.state.users.authenticate(form.username, form.password)
        if user is None:
            logger.warning("Connexion refusée", extra={"username": form.username})
            raise APIError(401, "Identifiant ou mot de passe incorrect.", headers={"WWW-Authenticate": "Bearer"})
        token, expires_in = create_access_token(user, request.app.state.settings)
        return TokenResponse(access_token=token, expires_in=expires_in, role=user.role)

    @router.post(
        "/v1/predict",
        response_model=PredictResponse,
        tags=["Prédiction"],
        summary="Classer une réclamation",
        description="Renvoie la classe prédite, sa probabilité, les 3 meilleures classes et la version du modèle.",
        responses={**E401, **E403, **E413, **E422, **E429, **E503},
    )
    def predict(request: Request, body: PredictRequest, _: User = Depends(require_user)) -> PredictResponse:
        _model_or_503(request)
        results, version = request.app.state.model.predict([body.text])
        return PredictResponse(**results[0], model_version=version, request_id=request.state.request_id)

    @router.post(
        "/v1/predict/batch",
        response_model=BatchPredictResponse,
        tags=["Prédiction"],
        summary="Classer jusqu'à 100 réclamations",
        responses={**E401, **E403, **E413, **E422, **E429, **E503},
    )
    def predict_batch(
        request: Request, body: BatchPredictRequest, _: User = Depends(require_user)
    ) -> BatchPredictResponse:
        _model_or_503(request)
        results, version = request.app.state.model.predict(body.texts)
        return BatchPredictResponse(
            results=results, count=len(results), model_version=version, request_id=request.state.request_id
        )

    @router.get(
        "/v1/model/info",
        response_model=ModelInfo,
        tags=["Modèle"],
        summary="Version, métriques et date d'entraînement du modèle servi",
        responses={**E401, **E403, **E429, **E503},
    )
    def model_info(request: Request, _: User = Depends(require_user)) -> ModelInfo:
        return ModelInfo(**_model_or_503(request).info())

    @router.post(
        "/v1/admin/reload",
        response_model=ReloadResponse,
        tags=["Administration"],
        summary="Recharger le modèle depuis l'alias champion",
        description="À appeler après une promotion ou un retour arrière dans le registre MLflow.",
        responses={**E401, **E403, **E429, **E503},
    )
    def reload_model(request: Request, admin: User = Depends(require_admin)) -> ReloadResponse:
        service: ModelService = request.app.state.model
        previous = service.current.version if service.ready else None
        try:
            loaded = service.load()
        except Exception as exc:
            logger.exception("Rechargement impossible ; l'ancien modèle reste servi")
            raise APIError(503, "Rechargement impossible ; l'ancien modèle reste servi.") from exc
        logger.info("Modèle rechargé", extra={"by": admin.username, "from": previous, "to": loaded.version})
        return ReloadResponse(status="reloaded", previous_version=previous, model=ModelInfo(**loaded.info()))

    @router.post(
        "/v1/feedback",
        response_model=FeedbackResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["Prédiction"],
        summary="Corriger une prédiction",
        description="Enregistre la bonne classe pour un futur ré-entraînement (conservation 90 jours).",
        responses={**E401, **E403, **E413, **E422, **E429},
    )
    def feedback(request: Request, body: FeedbackRequest, user: User = Depends(require_user)) -> FeedbackResponse:
        classes = set(_model_or_503(request).classes)
        if body.correct_label not in classes:
            raise APIError(422, f"Classe inconnue : {body.correct_label}.")
        entry = request.app.state.feedback.add({**body.model_dump(), "username": user.username})
        return FeedbackResponse(id=entry["id"], stored_at=entry["stored_at"])

    return router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(settings.log_level)
        settings.validate()
        app.state.users = UserStore.from_settings(settings)
        app.state.feedback.purge()
        try:
            app.state.model.load()
        except Exception:
            # L'API démarre quand même : /health répond, /ready renvoie 503 jusqu'au rechargement.
            logger.exception("Chargement du modèle impossible au démarrage")
        yield

    app = FastAPI(
        title="API de classification des réclamations clients",
        version=__version__,
        description=DESCRIPTION,
        openapi_tags=TAGS,
        root_path=settings.root_path,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.model = ModelService(settings)
    app.state.limiter = SlidingWindowLimiter(settings.rate_limit_per_minute)
    app.state.login_limiter = SlidingWindowLimiter(settings.login_rate_limit_per_minute)
    app.state.feedback = FeedbackStore(settings.feedback_path, settings.feedback_retention_days)

    errors.install(app)
    # Le dernier middleware ajouté est le plus externe : request_id d'abord, puis CORS, puis taille.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_body_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        allow_credentials=False,
    )
    app.add_middleware(RequestContextMiddleware)
    app.include_router(build_router())
    return app


app = create_app()
