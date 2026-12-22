"""Étape 1 du pipeline : ingestion, validation du schéma et regroupement des classes."""

from __future__ import annotations

import json
import logging

import pandas as pd

from src.config import class_mapping, ensure_parent, load_params, project_path, reports_dir
from src.schema import ingested_schema, raw_schema

logger = logging.getLogger(__name__)


def map_classes(df: pd.DataFrame, mapping: dict[str, str | None]) -> tuple[pd.DataFrame, dict]:
    """Associe chaque produit CFPB à sa classe ; les produits exclus ou inconnus sont retirés."""
    labels = df["product"].map(mapping)
    unknown = sorted(set(df.loc[~df["product"].isin(mapping), "product"]))
    excluded = int(df["product"].isin([p for p, c in mapping.items() if c is None]).sum())
    out = df.assign(label=labels).dropna(subset=["label"]).reset_index(drop=True)
    stats = {
        "rows_in": len(df),
        "excluded_products_rows": excluded,
        "unknown_products": unknown,
        "unknown_products_rows": int((~df["product"].isin(mapping)).sum()),
        "rows_out": len(out),
    }
    if unknown:
        logger.warning("Produits absents de params.yaml, exclus : %s", unknown)
    return out, stats


def ingest(df: pd.DataFrame, params: dict) -> tuple[pd.DataFrame, dict]:
    cfg = params["ingest"]
    df = raw_schema().validate(df, lazy=True)
    df["text"] = df["text"].str.strip()
    mapped, stats = map_classes(df, class_mapping(params))
    too_short = mapped["text"].str.len() < cfg["min_text_length"]
    mapped = mapped[~too_short].copy()
    mapped["text"] = mapped["text"].str.slice(0, cfg["max_text_length"])
    stats["dropped_too_short"] = int(too_short.sum())
    validated = ingested_schema(cfg["min_text_length"], cfg["max_text_length"]).validate(
        mapped.reset_index(drop=True), lazy=True
    )
    stats["rows_out"] = len(validated)
    stats["class_counts"] = validated["label"].value_counts().sort_index().to_dict()
    return validated, stats


def run(params: dict | None = None) -> dict:
    params = params or load_params()
    cfg = params["ingest"]
    raw = pd.read_csv(project_path(cfg["input"]), dtype={"product": str, "text": str})
    df, stats = ingest(raw, params)
    df.to_parquet(ensure_parent(project_path(cfg["output"])), index=False)
    ensure_parent(reports_dir(params) / "ingest_stats.json").write_text(
        json.dumps(stats, indent=2), encoding="utf-8", newline="\n"
    )
    logger.info("Ingestion : %s lignes valides", stats["rows_out"])
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(), indent=2))
