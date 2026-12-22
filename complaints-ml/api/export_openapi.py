"""Écrit le contrat OpenAPI versionné dans le dépôt : python -m api.export_openapi [chemin]."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from api.config import Settings
from api.main import create_app

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"


def render() -> str:
    spec = create_app(Settings()).openapi()
    return json.dumps(spec, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else DEFAULT_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Contrat OpenAPI écrit dans {path}")


if __name__ == "__main__":
    main()
