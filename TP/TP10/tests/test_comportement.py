
"""TP10 - Sprint 3 : tests de comportement du modele MaintAI."""

import joblib
import pandas as pd
import pytest

from maintai.config import FEATURES, get_settings
from maintai.evaluation import matrice_confusion, metriques

NORMAL = {
    "temperature_c": 60.0,
    "vibration_mm_s": 3.0,
    "load_pct": 60.0,
    "runtime_hours": 10000,
}

HAUSSES = {
    "temperature_c": 10,
    "vibration_mm_s": 2,
    "load_pct": 20,
    "runtime_hours": 5000,
}


@pytest.fixture
def model(trained_model):
    """Charger le modele entraine par la fixture."""
    return joblib.load(trained_model / "models" / "model.joblib")


def proba(model, releve: dict) -> float:
    """Calculer la probabilite de panne d'un releve."""
    X = pd.DataFrame([releve])[FEATURES]
    return float(model.predict_proba(X)[0, 1])


def test_qualite_minimale_au_seuil_choisi(model, trained_model):
    """Verifier les performances minimales du modele."""
    from maintai.data import load_data, split

    _, X_test, _, y_test = split(
        load_data(trained_model / "sensors.csv")
    )

    probabilites = model.predict_proba(X_test)[:, 1]

    matrice = matrice_confusion(
        list(y_test),
        list(probabilites),
        get_settings().threshold,
    )

    resultats = metriques(matrice)

    assert resultats["rappel"] >= 0.85
    assert resultats["precision"] >= 0.45


@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(
    model, variable
):
    """Une hausse d'usure ne doit pas reduire le risque."""

    releve_initial = NORMAL.copy()
    releve_modifie = NORMAL.copy()

    releve_modifie[variable] += HAUSSES[variable]

    risque_initial = proba(model, releve_initial)
    risque_modifie = proba(model, releve_modifie)

    assert risque_modifie >= risque_initial, (
        f"La hausse de {variable} a reduit le risque : "
        f"{risque_initial} -> {risque_modifie}"
    )


def test_l_ordre_des_champs_ne_change_rien(model):
    """L'ordre des champs ne doit pas modifier la prediction."""

    releve_initial = NORMAL.copy()

    releve_inverse = dict(
        reversed(list(NORMAL.items()))
    )

    probabilite_initiale = proba(
        model, releve_initial
    )

    probabilite_inverse = proba(
        model, releve_inverse
    )

    assert probabilite_inverse == pytest.approx(
        probabilite_initiale
    )


def test_une_machine_tres_usee_declenche_une_alerte(model):
    """Une machine tres usee doit depasser le seuil d'alerte."""

    releve_critique = {
        "temperature_c": 85.0,
        "vibration_mm_s": 9.0,
        "load_pct": 95.0,
        "runtime_hours": 19000,
    }

    probabilite = proba(model, releve_critique)

    seuil = get_settings().threshold

    assert probabilite >= seuil, (
        f"Risque {probabilite:.4f} inferieur "
        f"au seuil d'alerte {seuil:.2f}"
    )
