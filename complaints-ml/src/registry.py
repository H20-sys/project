"""Cycle de vie du modèle dans le registre MLflow : promotion, retour arrière, état.

    python -m src.registry status
    python -m src.registry promote              # promeut l'alias challenger s'il passe la porte de qualité
    python -m src.registry promote --version 4
    python -m src.registry rollback             # revient au champion précédent
    python -m src.registry rollback --to 2

Après une promotion ou un retour arrière, l'API recharge le modèle avec
POST /v1/admin/reload (rôle admin) ; voir docs/deploiement.md.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

import pandas as pd

from src import tracking
from src.config import load_params, project_path
from src.quality import check_with_params

logger = logging.getLogger(__name__)

CHAMPION, CHALLENGER = "champion", "challenger"


def _client(params: dict):
    tracking.setup(params["mlflow"]["experiment"])
    from mlflow import MlflowClient

    return MlflowClient()


def _alias_version(client, name: str, alias: str):
    from mlflow.exceptions import MlflowException

    try:
        return client.get_model_version_by_alias(name, alias)
    except MlflowException:
        return None


def _f1(version) -> float:
    try:
        return float(version.tags.get("f1_macro_test", "nan"))
    except (TypeError, ValueError):
        return float("nan")


def status(params: dict | None = None) -> list[dict]:
    params = params or load_params()
    client = _client(params)
    name = params["mlflow"]["model_name"]
    versions = client.search_model_versions(f"name='{name}'")
    if not versions:
        return []
    # search_model_versions ne renvoie pas toujours les alias : on les lit sur le modèle enregistré.
    aliases: dict[str, list[str]] = {}
    for alias, version in client.get_registered_model(name).aliases.items():
        aliases.setdefault(str(version), []).append(alias)
    return [
        {
            "version": str(v.version),
            "aliases": sorted(aliases.get(str(v.version), [])),
            "f1_macro_test": v.tags.get("f1_macro_test"),
            "run_id": v.run_id,
            "created": v.creation_timestamp,
        }
        for v in sorted(versions, key=lambda v: int(v.version))
    ]


def promote(version: str | None = None, params: dict | None = None) -> dict:
    """Passe un modèle en champion si la porte de qualité réussit et s'il bat le champion actuel."""
    params = params or load_params()
    client = _client(params)
    name = params["mlflow"]["model_name"]
    candidate = client.get_model_version(name, version) if version else _alias_version(client, name, CHALLENGER)
    if candidate is None:
        raise SystemExit("Aucun candidat : pas d'alias challenger ni de version indiquée.")

    import mlflow.sklearn

    model = mlflow.sklearn.load_model(f"models:/{name}/{candidate.version}")
    test_df = pd.read_parquet(project_path(params["split"]["output_dir"]) / "test.parquet")
    report = check_with_params(model, test_df, params)
    result = {"candidate": str(candidate.version), "quality": report.to_dict(), "promoted": False}

    champion = _alias_version(client, name, CHAMPION)
    if champion is not None and str(champion.version) == str(candidate.version):
        result["reason"] = "Cette version est déjà champion."
        return result
    if not report.passed:
        result["reason"] = "Porte de qualité échouée : " + " ; ".join(report.failures)
        return result
    if champion is not None and not report.f1_macro > _f1(champion):
        result["reason"] = (
            f"F1 macro {report.f1_macro:.4f} ne dépasse pas le champion v{champion.version} ({_f1(champion):.4f})."
        )
        return result

    client.set_model_version_tag(name, candidate.version, "quality_gate", "passed")
    if champion is not None:
        client.set_model_version_tag(name, candidate.version, "previous_champion", str(champion.version))
    client.set_registered_model_alias(name, CHAMPION, candidate.version)
    result.update(promoted=True, previous_champion=str(champion.version) if champion else None)
    logger.info("Version %s promue champion", candidate.version)
    return result


def rollback(to_version: str | None = None, params: dict | None = None) -> dict:
    """Réaffecte l'alias champion à une version antérieure (par défaut : le champion précédent)."""
    params = params or load_params()
    client = _client(params)
    name = params["mlflow"]["model_name"]
    current = _alias_version(client, name, CHAMPION)
    if to_version is None:
        if current is None or "previous_champion" not in current.tags:
            raise SystemExit("Pas de champion précédent connu : indiquez --to <version>.")
        to_version = current.tags["previous_champion"]
    client.get_model_version(name, to_version)  # erreur explicite si la version n'existe pas
    client.set_registered_model_alias(name, CHAMPION, to_version)
    logger.info("Alias champion : v%s -> v%s", current.version if current else None, to_version)
    return {"from": str(current.version) if current else None, "to": str(to_version)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    p_promote = sub.add_parser("promote")
    p_promote.add_argument("--version")
    p_rollback = sub.add_parser("rollback")
    p_rollback.add_argument("--to", dest="to_version")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.command == "status":
        print(json.dumps(status(), indent=2, default=str))
        return 0
    if args.command == "promote":
        result = promote(args.version)
        print(json.dumps(result, indent=2, default=str))
        return 0 if result["promoted"] or "déjà" in result.get("reason", "") else 1
    print(json.dumps(rollback(args.to_version), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
