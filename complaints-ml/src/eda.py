"""Analyse exploratoire des données brutes : distribution des produits et des classes, longueur des textes.

    python -m src.eda      # écrit reports/eda/eda.json et des figures PNG

Les chiffres alimentent le chapitre 2 du rapport (docs/rapport/02-donnees.md).
"""

from __future__ import annotations

import json
import logging

import pandas as pd

from src.cleaning import clean_texts
from src.config import class_mapping, load_params, project_path, reports_dir

logger = logging.getLogger(__name__)


def summarize(raw: pd.DataFrame, mapping: dict) -> dict:
    labels = raw["product"].map(mapping)
    lengths = raw["text"].fillna("").str.len()
    words = raw["text"].fillna("").str.split().str.len()
    clean = pd.Series(clean_texts(raw["text"]))
    return {
        "rows": len(raw),
        "products": raw["product"].value_counts().to_dict(),
        "classes": labels.value_counts(dropna=False).rename(index=lambda x: x or "exclu").to_dict(),
        "chars": lengths.describe(percentiles=[0.05, 0.5, 0.95]).round(1).to_dict(),
        "words": words.describe(percentiles=[0.05, 0.5, 0.95]).round(1).to_dict(),
        "share_with_masks": float(raw["text"].fillna("").str.contains("XXXX").mean()),
        "duplicates_after_cleaning": int(clean.duplicated().sum()),
        "years": pd.to_datetime(raw["date_received"], errors="coerce").dt.year.value_counts().sort_index().to_dict(),
    }


def plot(summary: dict, raw: pd.DataFrame, mapping: dict, out_dir) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    classes = pd.Series(summary["classes"]).sort_values()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    classes.plot.barh(ax=ax, color="#4C72B0")
    ax.set_xlabel("Nombre de réclamations")
    ax.set_title("Répartition des classes dans l'échantillon")
    fig.tight_layout()
    fig.savefig(out_dir / "classes.png", dpi=120)
    plt.close(fig)

    words = raw["text"].fillna("").str.split().str.len().clip(upper=1500)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(words, bins=60, color="#55A868")
    ax.set_xlabel("Nombre de mots (plafonné à 1 500)")
    ax.set_ylabel("Réclamations")
    ax.set_title("Longueur des textes")
    fig.tight_layout()
    fig.savefig(out_dir / "longueur_textes.png", dpi=120)
    plt.close(fig)


def run(params: dict | None = None) -> dict:
    params = params or load_params()
    raw = pd.read_csv(project_path(params["ingest"]["input"]), dtype={"text": str, "product": str})
    mapping = class_mapping(params)
    summary = summarize(raw, mapping)
    out_dir = reports_dir(params) / "eda"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "eda.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8", newline="\n")
    plot(summary, raw, mapping, out_dir)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(), indent=2, default=str))
