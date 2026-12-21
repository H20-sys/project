"""Tests de données (pandera) : le pipeline doit s'arrêter dès qu'une règle est violée."""

import pandas as pd
import pandera.errors as pe
import pytest

from src import ingest
from src.config import class_mapping
from src.labels import CLASS_LABELS_FR, CLASSES, label_fr
from src.schema import clean_schema, raw_schema


def raw_frame(**overrides) -> pd.DataFrame:
    data = {
        "complaint_id": [1, 2, 3],
        "date_received": ["2024-01-01", "2024-01-02", None],
        "product": ["Mortgage", "Debt collection", "Other financial service"],
        "text": [
            "My mortgage servicer lost my documents.",
            "A collector keeps calling me at work.",
            "Something about another financial service.",
        ],
    }
    data.update(overrides)
    return pd.DataFrame(data)


def test_params_mapping_matches_labels(base_params):
    mapping = class_mapping(base_params)
    targets = {v for v in mapping.values() if v is not None}
    assert targets == set(CLASSES), "chaque classe a au moins un produit, et aucune classe inconnue"
    assert 6 <= len(CLASSES) <= 8
    assert set(CLASS_LABELS_FR) == set(CLASSES)
    assert label_fr("mortgage") == "Prêt immobilier"
    assert label_fr("inconnue") == "inconnue"


def test_raw_schema_accepts_valid_frame():
    assert len(raw_schema().validate(raw_frame())) == 3


def test_raw_schema_rejects_missing_column():
    with pytest.raises(pe.SchemaErrors):
        raw_schema().validate(raw_frame().drop(columns=["product"]), lazy=True)


def test_raw_schema_rejects_extra_column():
    with pytest.raises(pe.SchemaErrors):
        raw_schema().validate(raw_frame().assign(extra=1), lazy=True)


def test_raw_schema_rejects_duplicate_ids():
    with pytest.raises(pe.SchemaErrors):
        raw_schema().validate(raw_frame(complaint_id=[1, 1, 2]), lazy=True)


def test_raw_schema_rejects_missing_text():
    with pytest.raises(pe.SchemaErrors):
        raw_schema().validate(raw_frame(text=["ok text here", None, "another one"]), lazy=True)


def test_ingest_maps_classes_and_excludes(base_params):
    df, stats = ingest.ingest(raw_frame(), base_params)
    assert sorted(df["label"]) == ["debt_collection", "mortgage"]
    assert stats["excluded_products_rows"] == 1
    assert stats["class_counts"] == {"debt_collection": 1, "mortgage": 1}


def test_ingest_reports_unknown_products(base_params):
    df, stats = ingest.ingest(raw_frame(product=["Mortgage", "Brand new product", "Mortgage"]), base_params)
    assert stats["unknown_products"] == ["Brand new product"]
    assert len(df) == 2


def test_ingest_drops_too_short_texts(base_params):
    df, stats = ingest.ingest(
        raw_frame(text=["short", "A collector keeps calling me.", "Another text here"]), base_params
    )
    assert stats["dropped_too_short"] == 1
    assert df["text"].str.len().min() >= base_params["ingest"]["min_text_length"]


def test_clean_schema_rejects_duplicate_clean_text(base_params):
    df, _ = ingest.ingest(raw_frame(), base_params)
    df["clean_text"] = "same text for everyone"
    with pytest.raises(pe.SchemaErrors):
        clean_schema().validate(df, lazy=True)


def test_ingest_run_writes_outputs(params):
    from src import download

    download.run(params)
    stats = ingest.run(params)
    assert stats["rows_out"] > 0
    written = pd.read_parquet(params["ingest"]["output"])
    assert len(written) == stats["rows_out"]
    assert set(written["label"]) <= set(CLASSES)


def test_class_mapping_assigns_each_product_once(base_params):
    groups = base_params["classes"]["groups"]
    products = [p for ps in groups.values() for p in ps] + base_params["classes"]["excluded"]
    assert len(products) == len(set(products)), "un produit n'appartient qu'à une seule classe"
    mapping = class_mapping(base_params)
    assert set(groups) == set(CLASSES)
    assert {label for label in mapping.values() if label} == set(CLASSES)
    assert mapping["Debt or credit management"] is None
