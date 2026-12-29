"""Construction des pipelines scikit-learn : TF-IDF (avec nettoyage intégré) puis classifieur."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from src.cleaning import clean_text

MODELS = ("logreg", "linearsvc", "complement_nb")


class CompactTfidfVectorizer(TfidfVectorizer):
    """TfidfVectorizer dont le vocabulaire est sérialisé en une seule chaîne.

    Le format skops (utilisé par MLflow, sans pickle arbitraire) traite un dictionnaire clé par clé, avec un
    coût super-linéaire : mesuré à 20 s pour 20 000 termes, plus d'une heure pour 200 000. Ici le
    vocabulaire part en une chaîne (termes séparés par des retours à la ligne, dans l'ordre des colonnes) :
    0,4 s pour 200 000 termes, prédictions identiques. Le nettoyage garantit qu'un terme ne contient
    jamais de retour à la ligne.
    """

    def __getstate__(self) -> dict[str, Any]:
        state = dict(super().__getstate__())  # copie : object.__getstate__ renvoie le __dict__ lui-même
        vocabulary = state.pop("vocabulary_", None)
        if vocabulary is not None:
            state["vocabulary_terms_"] = "\n".join(sorted(vocabulary, key=vocabulary.__getitem__))
        return state

    def __setstate__(self, state: dict[str, Any]) -> None:
        state = dict(state)
        terms = state.pop("vocabulary_terms_", None)
        super().__setstate__(state)
        if terms is not None:
            self.vocabulary_ = {term: i for i, term in enumerate(terms.split("\n"))} if terms else {}


def build_vectorizer(tfidf: dict[str, Any]) -> TfidfVectorizer:
    return CompactTfidfVectorizer(
        preprocessor=clean_text,
        lowercase=False,
        ngram_range=tuple(tfidf.get("ngram_range", (1, 2))),
        max_features=tfidf.get("max_features"),
        min_df=tfidf.get("min_df", 1),
        max_df=tfidf.get("max_df", 1.0),
        sublinear_tf=tfidf.get("sublinear_tf", True),
        dtype=np.float32,
    )


def build_classifier(
    model: str,
    *,
    C: float = 1.0,
    alpha: float = 0.3,
    class_weight: str | None = "balanced",
    calibration_cv: int = 3,
    max_iter: int = 2000,
    seed: int = 42,
):
    """Classifieur qui expose toujours predict_proba (exigé par l'API : 3 meilleures probabilités)."""
    if model == "logreg":
        return LogisticRegression(C=C, class_weight=class_weight, max_iter=max_iter, random_state=seed)
    if model == "linearsvc":
        svc = LinearSVC(C=C, class_weight=class_weight, max_iter=max_iter, random_state=seed)
        return CalibratedClassifierCV(estimator=svc, cv=calibration_cv, method="sigmoid")
    if model == "complement_nb":
        return ComplementNB(alpha=alpha)
    raise ValueError(f"Modèle inconnu : {model} (attendus : {', '.join(MODELS)})")


def build_pipeline(train_cfg: dict[str, Any], seed: int = 42, **clf_overrides) -> Pipeline:
    clf_kwargs = {
        "class_weight": train_cfg.get("class_weight"),
        "calibration_cv": train_cfg.get("calibration_cv", 3),
        "max_iter": train_cfg.get("max_iter", 2000),
        "seed": seed,
    }
    clf_kwargs.update(clf_overrides)
    return Pipeline(
        [
            ("tfidf", build_vectorizer(train_cfg.get("tfidf", {}))),
            ("clf", build_classifier(train_cfg["model"], **clf_kwargs)),
        ]
    )


def translate_grid(model: str, grid: dict[str, list]) -> dict[str, list]:
    """La grille de params.yaml parle de `clf__C` ; LinearSVC calibré l'expose sous `clf__estimator__C`."""
    if model != "linearsvc":
        return dict(grid)
    return {k.replace("clf__", "clf__estimator__", 1) if k.startswith("clf__") else k: v for k, v in grid.items()}


def top_k(model, texts: list[str], k: int = 3) -> list[list[tuple[str, float]]]:
    """Les k classes les plus probables, par texte, triées par probabilité décroissante."""
    proba = model.predict_proba(texts)
    classes = model.classes_
    order = np.argsort(-proba, axis=1, kind="stable")[:, :k]
    return [[(str(classes[j]), float(row[j])) for j in idx] for row, idx in zip(proba, order, strict=True)]
