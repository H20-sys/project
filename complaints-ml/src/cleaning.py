"""Étape 2 du pipeline : nettoyage des textes.

`clean_text` sert aussi de préprocesseur au vectoriseur TF-IDF : le modèle
enregistré nettoie lui-même ce qu'il reçoit, à l'entraînement comme dans l'API.
Le modèle devient ainsi insensible à la casse et à la ponctuation.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from collections.abc import Iterable

import pandas as pd

from src.config import ensure_parent, load_params, project_path, reports_dir

logger = logging.getLogger(__name__)

_URL = re.compile(r"(https?://\S+|www\.\S+)")
_EMAIL = re.compile(r"\S+@\S+\.\S+")
# Masques de la CFPB : dates « XX/XX/2019 », montants « {$1,200.00} », « XXXX ».
_MASKED_DATE = re.compile(r"\b(?:x{2}|\d{1,2})/(?:x{2}|\d{1,2})/(?:x{2,4}|\d{2,4})\b")
_AMOUNT = re.compile(r"\{\$[\d,.]*\}")
_APOSTROPHE = re.compile(r"['’`]")
_MASK = re.compile(r"\bx{2,}\b")
_NON_ALNUM = re.compile(r"[^a-z0-9\s]")
_SPACES = re.compile(r"\s+")


def clean_text(text: object) -> str:
    """Minuscules, sans accents, URL, e-mails, masques XXXX ni ponctuation. Idempotente.

    Les apostrophes sont supprimées (« don't » -> « dont ») et non remplacées par une espace :
    le texte nettoyé est le même avec ou sans ponctuation.
    """
    if not isinstance(text, str):
        return ""
    text = _APOSTROPHE.sub("", text)
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = _URL.sub(" ", text)
    text = _EMAIL.sub(" ", text)
    text = _MASKED_DATE.sub(" ", text)
    text = _AMOUNT.sub(" amount ", text)
    text = _NON_ALNUM.sub(" ", text)
    text = _MASK.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def clean_texts(texts: Iterable[object]) -> list[str]:
    return [clean_text(t) for t in texts]


def clean_frame(
    df: pd.DataFrame, min_length: int = 10, drop_duplicates: bool = True
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Ajoute la colonne `clean_text`, retire les textes trop courts et les doublons."""
    stats = {"rows_in": len(df)}
    out = df.copy()
    out["clean_text"] = clean_texts(out["text"])
    too_short = out["clean_text"].str.len() < min_length
    stats["dropped_too_short"] = int(too_short.sum())
    out = out[~too_short]
    if drop_duplicates:
        before = len(out)
        out = out.drop_duplicates(subset="clean_text", keep="first")
        stats["dropped_duplicates"] = before - len(out)
    stats["rows_out"] = len(out)
    return out.reset_index(drop=True), stats


def run(params: dict | None = None) -> dict[str, int]:
    params = params or load_params()
    cfg = params["clean"]
    df = pd.read_parquet(project_path(cfg["input"]))
    cleaned, stats = clean_frame(df, cfg["min_clean_length"], cfg["drop_duplicates"])
    output = ensure_parent(project_path(cfg["output"]))
    cleaned.to_parquet(output, index=False)
    stats_path = ensure_parent(reports_dir(params) / "clean_stats.json")
    stats_path.write_text(json.dumps(stats, indent=2), encoding="utf-8", newline="\n")
    logger.info("Nettoyage : %s", stats)
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(), indent=2))
