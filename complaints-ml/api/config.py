"""Configuration de l'API, lue uniquement dans les variables d'environnement (fichier .env hors dépôt)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _int(name: str, default: int) -> int:
    return int(_env(name, str(default)))


def _list(name: str, default: str) -> list[str]:
    return [item.strip() for item in (_env(name, default) or "").split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_env: str = "dev"
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 30
    admin_username: str | None = None
    admin_password: str | None = None
    user_username: str | None = None
    user_password: str | None = None
    model_source: str = "mlflow"  # mlflow | local | dummy
    mlflow_tracking_uri: str | None = None
    model_name: str = "complaint-classifier"
    model_alias: str = "champion"
    local_model_path: str = "models/model.joblib"
    rate_limit_per_minute: int = 60
    login_rate_limit_per_minute: int = 10
    max_body_bytes: int = 1_048_576
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:8501"])
    root_path: str = ""
    feedback_path: str = "data/feedback/feedback.jsonl"
    feedback_retention_days: int = 90
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            app_env=_env("APP_ENV", "dev"),
            jwt_secret_key=_env("JWT_SECRET_KEY", ""),
            jwt_algorithm=_env("JWT_ALGORITHM", "HS256"),
            jwt_expire_minutes=_int("JWT_EXPIRE_MINUTES", 30),
            admin_username=_env("ADMIN_USERNAME", "admin"),
            admin_password=_env("ADMIN_PASSWORD"),
            user_username=_env("USER_USERNAME", "user"),
            user_password=_env("USER_PASSWORD"),
            model_source=_env("MODEL_SOURCE", "mlflow"),
            mlflow_tracking_uri=_env("MLFLOW_TRACKING_URI"),
            model_name=_env("MODEL_NAME", "complaint-classifier"),
            model_alias=_env("MODEL_ALIAS", "champion"),
            local_model_path=_env("LOCAL_MODEL_PATH", "models/model.joblib"),
            rate_limit_per_minute=_int("RATE_LIMIT_PER_MINUTE", 60),
            login_rate_limit_per_minute=_int("LOGIN_RATE_LIMIT_PER_MINUTE", 10),
            max_body_bytes=_int("MAX_BODY_BYTES", 1_048_576),
            cors_origins=_list("CORS_ORIGINS", "http://localhost:8501"),
            root_path=_env("ROOT_PATH", ""),
            feedback_path=_env("FEEDBACK_PATH", "data/feedback/feedback.jsonl"),
            feedback_retention_days=_int("FEEDBACK_RETENTION_DAYS", 90),
            log_level=_env("LOG_LEVEL", "INFO"),
        )

    def validate(self) -> None:
        """Refuse de démarrer sans secret JWT solide ni comptes initiaux."""
        if len(self.jwt_secret_key) < 32:
            raise RuntimeError("JWT_SECRET_KEY manquant ou trop court (32 caractères minimum).")
        if not (self.admin_password and self.user_password):
            raise RuntimeError("ADMIN_PASSWORD et USER_PASSWORD doivent être définis (comptes initiaux).")
        if self.model_source not in {"mlflow", "local", "dummy"}:
            raise RuntimeError(f"MODEL_SOURCE inconnu : {self.model_source}")
        if self.app_env == "prod" and self.model_source == "dummy":
            raise RuntimeError("Le modèle factice est interdit en production.")
