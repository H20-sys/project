
"""Explicabilite du modele MaintAI par regression logistique."""

import argparse
import math
import sys

import joblib
import pandas as pd
from sklearn.inspection import permutation_importance

from maintai.config import FEATURES, SEED, get_settings
from maintai.data import load_data, split


def importance_globale(model) -> dict:
    """Coefficients de la regression logistique standardisee."""
    clf = model.named_steps["clf"]

    return {
        feature: round(float(coef), 3)
        for feature, coef in zip(FEATURES, clf.coef_[0])
    }


def importance_permutation(
    model, X, y, n_repeats: int = 10
) -> dict:
    """Importance par permutation avec average precision."""
    result = permutation_importance(
        model,
        X,
        y,
        scoring="average_precision",
        n_repeats=n_repeats,
        random_state=SEED,
    )

    return {
        feature: round(float(value), 3)
        for feature, value in zip(
            FEATURES, result.importances_mean
        )
    }


def contributions(model, releve: dict) -> dict:
    """Contributions exactes sur l'echelle du logit."""

    scaler = model.named_steps["scale"]
    clf = model.named_steps["clf"]

    X = pd.DataFrame([releve])[FEATURES]
    z = scaler.transform(X)[0]

    coefficients = clf.coef_[0]
    base = float(clf.intercept_[0])

    valeurs = {
        feature: float(coef * valeur)
        for feature, coef, valeur in zip(
            FEATURES, coefficients, z
        )
    }

    valeurs_triees = sorted(
        valeurs.items(),
        key=lambda item: abs(item[1]),
        reverse=True,
    )

    logit = base + sum(valeurs.values())

    probabilite = 1 / (1 + math.exp(-logit))

    return {
        "base": round(base, 3),
        "contributions": {
            feature: round(valeur, 3)
            for feature, valeur in valeurs_triees
        },
        "logit": round(logit, 3),
        "probabilite": round(probabilite, 4),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m maintai.explain"
    )

    parser.add_argument(
        "--temperature", type=float, default=72.5
    )
    parser.add_argument(
        "--vibration", type=float, default=6.1
    )
    parser.add_argument(
        "--charge", type=float, default=85.0
    )
    parser.add_argument(
        "--heures", type=float, default=15000
    )

    args = parser.parse_args(
        sys.argv[1:] if argv is None else argv
    )

    settings = get_settings()
    model = joblib.load(settings.model_path)

    _, X_test, _, y_test = split(
        load_data(settings.data_path)
    )

    print(
        "Coefficients :",
        importance_globale(model),
    )

    print(
        "Importance par permutation :",
        importance_permutation(model, X_test, y_test),
    )

    releve = {
        "temperature_c": args.temperature,
        "vibration_mm_s": args.vibration,
        "load_pct": args.charge,
        "runtime_hours": args.heures,
    }

    explication = contributions(model, releve)

    print(f"Releve : {releve}")
    print(f"Base : {explication['base']:+.3f}")

    for feature, valeur in explication[
        "contributions"
    ].items():
        print(f"{feature:16s} {valeur:+.3f}")

    print(
        f"Logit : {explication['logit']:+.3f}"
    )
    print(
        f"Probabilite : "
        f"{explication['probabilite']:.4f}"
    )

    proba_modele = model.predict_proba(
        pd.DataFrame([releve])[FEATURES]
    )[0, 1]

    print(f"Probabilite du modele : {proba_modele:.4f}")


if __name__ == "__main__":
    main()
