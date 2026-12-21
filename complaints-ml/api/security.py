"""Authentification (mots de passe argon2, jetons JWT de 30 min), rôles et limitation de débit."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from api.config import Settings
from api.errors import APIError

ISSUER = "complaints-api"
ROLES = ("user", "admin")

_hasher = PasswordHasher()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="v1/auth/token", auto_error=False)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


@dataclass(frozen=True)
class User:
    username: str
    role: str
    password_hash: str


class UserStore:
    """Comptes initiaux créés au démarrage à partir des variables d'environnement (jamais dans le dépôt)."""

    def __init__(self, users: list[User]):
        self._users = {u.username: u for u in users}
        # Empreinte factice : un identifiant inconnu coûte autant qu'un mauvais mot de passe.
        self._dummy_hash = hash_password(uuid.uuid4().hex)

    @classmethod
    def from_settings(cls, settings: Settings) -> UserStore:
        return cls(
            [
                User(settings.admin_username, "admin", hash_password(settings.admin_password)),
                User(settings.user_username, "user", hash_password(settings.user_password)),
            ]
        )

    def get(self, username: str) -> User | None:
        return self._users.get(username)

    def authenticate(self, username: str, password: str) -> User | None:
        user = self._users.get(username)
        if user is None:
            verify_password(self._dummy_hash, password)
            return None
        return user if verify_password(user.password_hash, password) else None


def create_access_token(user: User, settings: Settings, expires_minutes: int | None = None) -> tuple[str, int]:
    minutes = settings.jwt_expire_minutes if expires_minutes is None else expires_minutes
    now = datetime.now(UTC)
    claims = {
        "sub": user.username,
        "role": user.role,
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, minutes * 60


def decode_token(token: str, settings: Settings) -> dict:
    try:
        return jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Jeton expiré.") from exc
    except jwt.InvalidTokenError as exc:
        raise _unauthorized("Jeton invalide.") from exc


def _unauthorized(message: str) -> APIError:
    return APIError(401, message, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(request: Request, token: str | None = Depends(oauth2_scheme)) -> User:
    if not token:
        raise _unauthorized("Authentification requise : jeton Bearer manquant.")
    claims = decode_token(token, request.app.state.settings)
    user = request.app.state.users.get(claims["sub"])
    if user is None or user.role != claims.get("role"):
        raise _unauthorized("Jeton invalide.")
    request.scope.setdefault("state", {})["username"] = user.username
    return user


def authorize(*roles: str):
    """Dépendance : utilisateur authentifié, rôle autorisé, puis limite de débit par utilisateur."""

    def dependency(request: Request, user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise APIError(403, "Rôle insuffisant pour cette opération.")
        allowed, retry_after = request.app.state.limiter.hit(user.username)
        if not allowed:
            raise APIError(
                429,
                f"Limite de {request.app.state.settings.rate_limit_per_minute} requêtes par minute atteinte.",
                headers={"Retry-After": str(retry_after)},
            )
        return user

    return dependency


require_user = authorize("user", "admin")
require_admin = authorize("admin")
