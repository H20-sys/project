
"""Évaluer le modèle MaintAI : matrice de confusion, métriques et coûts.

Usage :
    python -m maintai.evaluation
    python -m maintai.evaluation --cout-panne 10000 --cout-alerte 1500
"""

import argparse
import json
import sys

import joblib

from maintai.config import get_settings
from maintai.data import load_data, split

SEUILS = [round(0.05 * i, 2) for i in range(1, 20)]


def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Calculer VP, FP, FN et VN pour un seuil donné."""

    vp = 0
    fp = 0
    fn = 0
    vn = 0

    for y, p in zip(y_vrai, proba):
        alerte = p >= seuil

        if alerte and y == 1:
            vp += 1
        elif alerte and y == 0:
            fp += 1
        elif not alerte and y == 1:
            fn += 1
        else:
            vn += 1

    return {
        "vp": vp,
        "fp": fp,
        "fn": fn,
        "vn": vn,
    }


def metriques(m: dict) -> dict:
    """Calculer rappel, précision et F1."""

    vp = m["vp"]
    fp = m["fp"]
    fn = m["fn"]

    rappel = (
        vp / (vp + fn)
        if vp + fn > 0
        else 0.0
    )

    precision = (
        vp / (vp + fp)
        if vp + fp > 0
        else 0.0
    )

    f1 = (
        2 * rappel * precision / (rappel + precision)
        if rappel + precision > 0
        else 0.0
    )

    return {
        "rappel": round(rappel, 3),
        "precision": round(precision, 3),
        "f1": round(f1, 3),
    }


def cout(
    m: dict,
    cout_panne: float,
    cout_alerte: float,
) -> float:
    """Calculer le coût économique des erreurs de prédiction."""

    cout_faux_negatifs = m["fn"] * cout_panne
    cout_faux_positifs = m["fp"] * cout_alerte

    return cout_faux_negatifs + cout_faux_positifs


def balayer(
    y_vrai,
    proba,
    cout_panne: float,
    cout_alerte: float,
    seuils=SEUILS,
) -> list[dict]:
    """Évaluer tous les seuils de décision."""

    lignes = []

    for s in seuils:
        m = matrice_confusion(y_vrai, proba, s)

        lignes.append({
            "seuil": s,
            **m,
            **metriques(m),
            "cout": cout(m, cout_panne, cout_alerte),
        })

    return lignes


def meilleur_seuil(lignes: list[dict]) -> dict:
    """Sélectionner le seuil de coût minimal.

    En cas d'égalité de coût, choisir le seuil le plus élevé.
    """

    return min(
        lignes,
        key=lambda ligne: (
            ligne["cout"],
            -ligne["seuil"],
        ),
    )


def seuil_theorique(
    cout_panne: float,
    cout_alerte: float,
) -> float:
    """Calculer le seuil théorique avec probabilités calibrées."""

    return cout_alerte / (cout_panne + cout_alerte)


def main(argv: list[str] | None = None) -> dict:
    """Exécuter l'évaluation et enregistrer les résultats."""

    parser = argparse.ArgumentParser(
        prog="python -m maintai.evaluation"
    )

    parser.add_argument(
        "--cout-panne",
        type=float,
        default=10000,
        help="Coût d'une panne non détectée (DH)",
    )

    parser.add_argument(
        "--cout-alerte",
        type=float,
        default=1500,
        help="Coût d'une fausse alerte (DH)",
    )

    args = parser.parse_args(
        sys.argv[1:] if argv is None else argv
    )

    settings = get_settings()

    model = joblib.load(settings.model_path)

    _, X_test, _, y_test = split(
        load_data(settings.data_path)
    )

    proba = model.predict_proba(X_test)[:, 1]

    lignes = balayer(
        list(y_test),
        list(proba),
        args.cout_panne,
        args.cout_alerte,
    )

    meilleur = meilleur_seuil(lignes)

    print(
        f"{'seuil':>6} "
        f"{'VP':>4} "
        f"{'FP':>4} "
        f"{'FN':>4} "
        f"{'VN':>4} "
        f"{'rappel':>7} "
        f"{'précision':>9} "
        f"{'F1':>6} "
        f"{'coût (DH)':>11}"
    )

    for ligne in lignes:
        marque = (
            "  <- le moins cher"
            if ligne is meilleur
            else ""
        )

        print(
            f"{ligne['seuil']:6.2f} "
            f"{ligne['vp']:4d} "
            f"{ligne['fp']:4d} "
            f"{ligne['fn']:4d} "
            f"{ligne['vn']:4d} "
            f"{ligne['rappel']:7.3f} "
            f"{ligne['precision']:9.3f} "
            f"{ligne['f1']:6.3f} "
            f"{ligne['cout']:11,.0f}"
            f"{marque}"
        )

    theorie = seuil_theorique(
        args.cout_panne,
        args.cout_alerte,
    )

    print(
        f"Seuil théorique : {theorie:.3f} ; "
        f"seuil mesuré le moins cher : "
        f"{meilleur['seuil']:.2f}"
    )

    print(
        "Pour l'adopter : "
        "python -m maintai.train "
        f"--threshold {meilleur['seuil']}"
    )

    resultat = {
        "cout_panne": args.cout_panne,
        "cout_alerte": args.cout_alerte,
        "seuil_theorique": round(theorie, 3),
        "meilleur": meilleur,
        "lignes": lignes,
    }

    settings.models_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    fichier_sortie = (
        settings.models_dir / "evaluation.json"
    )

    fichier_sortie.write_text(
        json.dumps(
            resultat,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return resultat


if __name__ == "__main__":
    main()
