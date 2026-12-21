"""Tests de modèle : porte de qualité (seuil F1, 50 cas de référence, invariance, déterminisme).

La porte est d'abord vérifiée sur un modèle entraîné sur données synthétiques (CI),
puis, si models/model.joblib existe, sur le vrai modèle (marqueur real_model).
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from src.config import ROOT
from src.quality import check, check_with_params, is_deterministic, load_golden, variants

GOLDEN = ROOT / "data" / "reference" / "golden_cases.csv"
REAL_MODEL = ROOT / "models" / "model.joblib"
REAL_TEST = ROOT / "data" / "processed" / "test.parquet"


def test_golden_set_has_50_cases_covering_all_classes(base_params):
    golden = load_golden(params=base_params)
    assert len(golden) == 50
    assert golden["text"].str.len().between(10, 5000).all()
    assert set(golden["label"]) == set(base_params["classes"]["groups"])


def test_variants_cover_noise_removed_by_cleaning():
    from src.cleaning import clean_text

    text = "My card, it's charged twice."
    for variant in variants(text)[-3:]:  # URL, masques XXXX, apostrophe typographique
        assert clean_text(variant) == clean_text(text)


def test_variants_keep_meaning():
    out = variants("My card, it's charged.")
    assert "MY CARD, IT'S CHARGED." in out
    assert "My card its charged" in out
    assert len(out) == 10


def test_gate_passes_on_good_model(pipeline_run, trained_model):
    _, root, _ = pipeline_run
    test_df = pd.read_parquet(root / "processed" / "test.parquet")
    golden = test_df.sample(50, random_state=0)[["text", "label"]]
    report = check(trained_model, test_df, golden, min_f1=0.5, min_golden_accuracy=0.5)
    assert report.passed, report.failures
    assert report.invariance_rate == 1.0
    assert report.deterministic
    assert report.to_dict()["passed"] is True


def test_gate_fails_with_explicit_reasons(pipeline_run, trained_model):
    _, root, _ = pipeline_run
    test_df = pd.read_parquet(root / "processed" / "test.parquet")
    golden = test_df.head(20)[["text", "label"]].assign(label="money_transfer")
    report = check(trained_model, test_df, golden, min_f1=1.01, min_golden_accuracy=0.99)
    assert not report.passed
    assert any("F1 macro" in f for f in report.failures)
    assert any("référence" in f for f in report.failures)
    assert report.golden_errors


class RandomModel:
    classes_ = np.array(["a", "b"])

    def predict_proba(self, texts):
        rng = np.random.default_rng()
        p = rng.random((len(texts), 1))
        return np.hstack([p, 1 - p])

    def predict(self, texts):
        return self.classes_[np.argmax(self.predict_proba(texts), axis=1)]


def test_non_deterministic_model_is_detected():
    assert not is_deterministic(RandomModel(), ["one text", "two texts"] * 20)


@pytest.mark.real_model
@pytest.mark.skipif(not (REAL_MODEL.exists() and REAL_TEST.exists()), reason="modèle réel non entraîné (dvc repro)")
def test_real_model_passes_quality_gate(base_params):
    """Ce que vérifie `python -m src.registry promote` avant toute promotion en champion."""
    model = joblib.load(Path(REAL_MODEL))
    report = check_with_params(model, pd.read_parquet(REAL_TEST), base_params)
    assert report.passed, report.to_dict()
