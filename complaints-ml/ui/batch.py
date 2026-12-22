"""Lecture d'un CSV importé et classification par lots, sans dépendance à Streamlit (testable seule)."""

from __future__ import annotations

import io

import pandas as pd

from ui.api_client import BATCH_SIZE, ApiClient, is_valid_text

INVALID = "texte invalide"
INVALID_FR = "texte invalide (10 à 5 000 caractères)"


def read_csv(raw: bytes) -> pd.DataFrame:
    """CSV en UTF-8 ou Latin-1, séparateur détecté automatiquement (virgule, point-virgule...)."""
    for encoding in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(raw), encoding=encoding, sep=None, engine="python")
        except UnicodeDecodeError:
            continue
    raise ValueError("Encodage du fichier non reconnu.")  # pragma: no cover - latin-1 lit tout octet


def text_columns(df: pd.DataFrame) -> list[str]:
    columns = [c for c in df.columns if pd.api.types.is_string_dtype(df[c]) or df[c].dtype == object]
    return columns or list(df.columns)


def classify_frame(df: pd.DataFrame, column: str, token: str, api: ApiClient, on_progress=None) -> pd.DataFrame:
    """Classe une colonne par lots de 100 ; les textes invalides sont signalés sans être envoyés."""
    texts = df[column].astype("string").fillna("").tolist()
    valid_idx = [i for i, t in enumerate(texts) if is_valid_text(t)]
    labels = [INVALID] * len(texts)
    labels_fr = [INVALID_FR] * len(texts)
    confidences: list[float | None] = [None] * len(texts)
    for start in range(0, len(valid_idx), BATCH_SIZE):
        chunk = valid_idx[start : start + BATCH_SIZE]
        response = api.predict_batch(token, [texts[i] for i in chunk])
        for i, result in zip(chunk, response["results"], strict=True):
            labels[i], labels_fr[i], confidences[i] = result["label"], result["label_fr"], result["confidence"]
        if on_progress is not None:
            on_progress(min(1.0, (start + len(chunk)) / max(1, len(valid_idx))))
    return df.assign(classe=labels, classe_fr=labels_fr, confiance=confidences)
