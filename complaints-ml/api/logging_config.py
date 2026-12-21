"""Journaux JSON, une ligne par événement, avec request_id. Le texte des réclamations n'y figure jamais."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_STANDARD = set(logging.LogRecord("", 0, "", 0, "", None, None).__dict__) | {"message", "asctime"}
# Champs interdits dans les journaux, même passés par erreur dans `extra`.
_FORBIDDEN = {"text", "texts", "password", "token", "access_token", "authorization"}


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or request_id_var.get(),
        }
        for key, value in record.__dict__.items():
            if key not in _STANDARD and key not in payload and key not in _FORBIDDEN:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure(level: str = "INFO") -> None:
    """Installe un seul gestionnaire JSON sur la sortie standard (idempotent)."""
    root = logging.getLogger()
    for handler in [h for h in root.handlers if getattr(h, "_complaints_json", False)]:
        root.removeHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    handler._complaints_json = True
    root.addHandler(handler)
    root.setLevel(level.upper())
    # Les journaux d'accès d'uvicorn feraient doublon avec ceux du middleware.
    logging.getLogger("uvicorn.access").disabled = True
