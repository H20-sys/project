"""Contrats de données vérifiés par pandera : le pipeline s'arrête à la première violation."""

from __future__ import annotations

import pandera.pandas as pa

from src.labels import CLASSES

RAW_COLUMNS = ["complaint_id", "date_received", "product", "text"]


def raw_schema() -> pa.DataFrameSchema:
    """Fichier brut data/raw/complaints.csv, tel que produit par src.download."""
    return pa.DataFrameSchema(
        {
            "complaint_id": pa.Column(int, unique=True, checks=pa.Check.ge(0)),
            "date_received": pa.Column(str, nullable=True),
            "product": pa.Column(str, checks=pa.Check.str_length(min_value=1)),
            "text": pa.Column(str, nullable=False),
        },
        strict=True,
        coerce=True,
    )


def ingested_schema(min_length: int = 10, max_length: int = 20000) -> pa.DataFrameSchema:
    """Sortie de l'étape 1 : une classe attendue et un texte non vide par ligne."""
    return pa.DataFrameSchema(
        {
            "complaint_id": pa.Column(int, unique=True),
            "date_received": pa.Column(str, nullable=True),
            "product": pa.Column(str),
            "text": pa.Column(str, checks=pa.Check.str_length(min_value=min_length, max_value=max_length)),
            "label": pa.Column(str, checks=pa.Check.isin(CLASSES)),
        },
        strict=True,
        coerce=True,
    )


def clean_schema(min_length: int = 10) -> pa.DataFrameSchema:
    """Sortie de l'étape 2 : texte nettoyé non vide et sans doublon."""
    schema = ingested_schema(min_length=0)
    return schema.add_columns(
        {"clean_text": pa.Column(str, checks=pa.Check.str_length(min_value=min_length), unique=True)}
    )
