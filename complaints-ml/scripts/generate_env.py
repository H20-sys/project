"""Crée .env à partir de .env.example en remplaçant chaque « change-me » par un secret aléatoire.

    python scripts/generate_env.py            # refuse d'écraser un .env existant
    python scripts/generate_env.py --force    # régénère tous les secrets
    python scripts/generate_env.py --prod     # APP_ENV=prod

Les mots de passe générés des comptes initiaux sont affichés une seule fois : notez-les.
"""

from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def generate(example: str, prod: bool) -> tuple[str, dict[str, str]]:
    shown: dict[str, str] = {}
    lines = []
    for line in example.splitlines():
        key, sep, value = line.partition("=")
        if sep and not line.lstrip().startswith("#"):
            if value.startswith("change-me"):
                value = secrets.token_urlsafe(48 if key == "JWT_SECRET_KEY" else 18)
                if key.endswith("PASSWORD") and key != "POSTGRES_PASSWORD":
                    shown[key] = value
            if key == "APP_ENV" and prod:
                value = "prod"
            line = f"{key}={value}"
        lines.append(line)
    return "\n".join(lines) + "\n", shown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--prod", action="store_true")
    parser.add_argument("--output", default=str(ROOT / ".env"))
    args = parser.parse_args(argv)
    target = Path(args.output)
    if target.exists() and not args.force:
        print(f"{target} existe déjà : --force pour le régénérer.", file=sys.stderr)
        return 1
    content, shown = generate((ROOT / ".env.example").read_text(encoding="utf-8"), args.prod)
    target.write_text(content, encoding="utf-8", newline="\n")
    print(f"{target} créé.")
    for key, value in shown.items():
        print(f"  {key} = {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
