"""Corrections envoyées par les agents, pour un futur ré-entraînement.

Stockage JSONL sur un volume ; les entrées plus anciennes que FEEDBACK_RETENTION_DAYS
(90 jours par défaut) sont supprimées au démarrage et lors des écritures.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path


class FeedbackStore:
    def __init__(self, path: str | Path, retention_days: int = 90):
        self.path = Path(path)
        self.retention = timedelta(days=retention_days)
        self._lock = threading.Lock()
        self._last_purge: datetime | None = None

    def add(self, record: dict) -> dict:
        now = datetime.now(UTC)
        entry = {"id": uuid.uuid4().hex, "stored_at": now.isoformat(timespec="seconds"), **record}
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if self._last_purge is None or now - self._last_purge > timedelta(days=1):
            self.purge(now)
        return entry

    def purge(self, now: datetime | None = None) -> int:
        """Supprime les corrections trop anciennes ; renvoie le nombre de lignes supprimées."""
        now = now or datetime.now(UTC)
        self._last_purge = now
        with self._lock:
            if not self.path.exists():
                return 0
            kept, removed = [], 0
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    stored = datetime.fromisoformat(json.loads(line)["stored_at"])
                except (ValueError, KeyError, TypeError):
                    removed += 1
                    continue
                if now - stored <= self.retention:
                    kept.append(line)
                else:
                    removed += 1
            if removed:
                self.path.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8", newline="\n")
            return removed

    def count(self) -> int:
        if not self.path.exists():
            return 0
        return sum(1 for _ in self.path.open(encoding="utf-8"))
