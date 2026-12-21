import numpy as np
import pytest

from src.features import build_classifier, build_pipeline, top_k, translate_grid

TEXTS = [
    "my credit card was charged twice",
    "the card issuer raised my apr",
    "my mortgage servicer lost my documents",
    "foreclosure on my home loan escrow",
] * 6
LABELS = ["credit_card", "credit_card", "mortgage", "mortgage"] * 6


@pytest.mark.parametrize("model", ["logreg", "linearsvc", "complement_nb"])
def test_every_model_exposes_probabilities(model):
    cfg = {"model": model, "tfidf": {"min_df": 1}, "calibration_cv": 2, "class_weight": "balanced"}
    pipe = build_pipeline(cfg, seed=0).fit(TEXTS, LABELS)
    proba = pipe.predict_proba(["charged twice on my card"])
    assert proba.shape == (1, 2)
    assert np.isclose(proba.sum(), 1.0)
    assert pipe.predict(["CHARGED TWICE ON MY CARD!!!"])[0] == "credit_card"


def test_unknown_model():
    with pytest.raises(ValueError, match="Modèle inconnu"):
        build_classifier("random_forest")


def test_translate_grid():
    assert translate_grid("linearsvc", {"clf__C": [1], "tfidf__min_df": [2]}) == {
        "clf__estimator__C": [1],
        "tfidf__min_df": [2],
    }
    assert translate_grid("logreg", {"clf__C": [1]}) == {"clf__C": [1]}


def test_top_k_sorted():
    pipe = build_pipeline({"model": "logreg", "tfidf": {"min_df": 1}}, seed=0).fit(TEXTS, LABELS)
    ranking = top_k(pipe, ["my mortgage escrow"], k=3)[0]
    assert len(ranking) == 2  # seulement 2 classes dans ce mini-jeu
    assert ranking[0][0] == "mortgage"
    assert ranking[0][1] >= ranking[1][1]


def test_compact_vectorizer_round_trips_with_skops_and_pickle():
    import pickle

    import numpy as np
    import skops.io as sio

    from src.features import CompactTfidfVectorizer, build_vectorizer
    from src.train import skops_trusted_types

    texts = ["My credit card was charged twice", "The debt collector keeps calling me", "Mortgage escrow error"] * 5
    vectorizer = build_vectorizer({"ngram_range": [1, 2], "min_df": 1})
    assert isinstance(vectorizer, CompactTfidfVectorizer)
    expected = vectorizer.fit_transform(texts).toarray()
    trusted = skops_trusted_types(vectorizer)
    assert "src.features.CompactTfidfVectorizer" in trusted
    for restored in (sio.loads(sio.dumps(vectorizer), trusted=trusted), pickle.loads(pickle.dumps(vectorizer))):  # noqa: S301
        assert restored.vocabulary_ == vectorizer.vocabulary_
        assert np.array_equal(restored.transform(texts).toarray(), expected)
    assert vectorizer.vocabulary_  # la sérialisation ne vide pas l'objet d'origine


def test_skops_trusted_types_rejects_foreign_types():
    import pytest

    from src.train import skops_trusted_types

    class Foreign:
        pass

    with pytest.raises(ValueError, match="non autorisés"):
        skops_trusted_types(Foreign())
