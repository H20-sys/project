"""Étape 3 du pipeline : découpage stratifié entraînement / validation / test, graine fixe."""

from __future__ import annotations

import json
import logging

import pandas as pd
from sklearn.model_selection import train_test_split

from src.config import ensure_parent, load_params, project_path, reports_dir
from src.schema import clean_schema

logger = logging.getLogger(__name__)

SPLITS = ("train", "val", "test")


def stratified_split(df: pd.DataFrame, train: float, val: float, test: float, seed: int) -> dict[str, pd.DataFrame]:
    if abs(train + val + test - 1.0) > 1e-6:
        raise ValueError(f"Les proportions doivent sommer à 1 (reçu {train + val + test:.3f})")
    train_df, rest = train_test_split(df, train_size=train, stratify=df["label"], random_state=seed)
    val_share = val / (val + test)
    val_df, test_df = train_test_split(rest, train_size=val_share, stratify=rest["label"], random_state=seed)
    return {
        name: part.sort_values("complaint_id").reset_index(drop=True)
        for name, part in zip(SPLITS, (train_df, val_df, test_df), strict=True)
    }


def run(params: dict | None = None) -> dict:
    params = params or load_params()
    cfg = params["split"]
    df = pd.read_parquet(project_path(cfg["input"]))
    df = clean_schema(params["clean"]["min_clean_length"]).validate(df, lazy=True)
    parts = stratified_split(df, cfg["train"], cfg["val"], cfg["test"], params["seed"])
    out_dir = project_path(cfg["output_dir"])
    stats: dict = {}
    for name, part in parts.items():
        part.to_parquet(ensure_parent(out_dir / f"{name}.parquet"), index=False)
        stats[name] = {"rows": len(part), "class_counts": part["label"].value_counts().to_dict()}
    ensure_parent(reports_dir(params) / "split_stats.json").write_text(
        json.dumps(stats, indent=2, sort_keys=True), encoding="utf-8", newline="\n"
    )
    logger.info("Découpage : %s", {k: v["rows"] for k, v in stats.items()})
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(), indent=2))
