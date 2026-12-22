# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe :** …  ·  **Membres :*KIMATH ELMER* …  ·  **Date :** …

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP10.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP10`)

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
( 27 failed, 106 passed)
```

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Avec une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH, le seuil le moins cher sera-t-il plus haut ou plus bas que 0,3 ? Pourquoi ?

…

Vos fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
(collez ici)
```

Sortie de `python -m maintai.evaluation` :

```
(  seuil   VP   FP   FN   VN  rappel précision     F1   coût (DH)
  0.05  132  229    4  635   0.971     0.366  0.531     383,500
  0.10  125  163   11  701   0.919     0.434  0.590     354,500
  0.15  119  119   17  745   0.875     0.500  0.636     348,500  <- le moins cher
  0.20  114   96   22  768   0.838     0.543  0.659     364,000
  0.25  108   78   28  786   0.794     0.581  0.671     397,000
  0.30  102   62   34  802   0.750     0.622  0.680     433,000
  0.35   98   53   38  811   0.721     0.649  0.683     459,500
  0.40   93   47   43  817   0.684     0.664  0.674     500,500
  0.45   87   37   49  827   0.640     0.702  0.669     545,500
  0.50   78   28   58  836   0.574     0.736  0.645     622,000
  0.55   72   22   64  842   0.529     0.766  0.626     673,000
  0.60   65   18   71  846   0.478     0.783  0.594     737,000
  0.65   62   15   74  849   0.456     0.805  0.582     762,500
  0.70   55   10   81  854   0.404     0.846  0.547     825,000
  0.75   49    5   87  859   0.360     0.907  0.516     877,500
  0.80   37    4   99  860   0.272     0.902  0.418     996,000
  0.85   33    2  103  862   0.243     0.943  0.386   1,033,000
  0.90   22    1  114  863   0.162     0.957  0.277   1,141,500
  0.95   13    0  123  864   0.096     1.000  0.174   1,230,000
Seuil théorique : 0.130 ; seuil mesuré le moins cher : 0.15

Pourquoi le seuil du meilleur F1 n'est-il pas le moins cher ?

…

## 3. Sprint 2 : expliquer le modèle

Sortie de `python -m maintai.explain` :

```
(Coefficients (effet d'un écart-type sur le logit) : {'temperature_c': 1.37, 'vibration_mm_s': 2.164, 'load_pct': 1.248, 'runtime_hours': 0.718}
Importance par permutation (baisse de l'average precision) : {'temperature_c': 0.171, 'vibration_mm_s': 0.519, 'load_pct': 0.162, 'runtime_hours': 0.055}
Relevé : {'temperature_c': 72.5, 'vibration_mm_s': 6.1, 'load_pct': 85.0, 'runtime_hours': 15000}
  base (relevé moyen) : -3.728
  vibration_mm_s   +3.125
  temperature_c    +1.733
  load_pct         +1.313
  runtime_hours    +0.619
  logit = +3.062  ->  probabilité 0.9553
  le modèle donne : 0.9553)
```

L'ordre des variables (coefficients, puis permutation) est-il le même ? Est-il celui que vous attendiez en lisant `maintai/dataset.py` ?

…

Vos fonctions `importance_globale`, `contributions` et la route `/v1/explain` :

```python
(collez ici)
```

Un relevé de votre choix envoyé à `/v1/explain` (dans `/docs`), et ce que vous diriez au chef d'équipe en une phrase :

```
(collez ici)
```

…

## 4. Sprint 3 : tester le comportement, documenter, livrer

Vos tests de `tests/test_comportement.py` :

```python
("""TP10 · sprint 3 : tester le comportement du modèle, et pas seulement le code.

Trois familles :
  - la qualité minimale : le modèle doit rester au-dessus d'un niveau convenu, sinon la CI est rouge ;
  - les tests de direction : plus de vibration ne doit jamais faire baisser le risque ;
  - les tests d'invariance : ce qui ne doit rien changer ne change rien.
"""
import joblib
import pandas as pd
import pytest

from maintai.config import FEATURES, get_settings
from maintai.evaluation import matrice_confusion, metriques

NORMAL = {"temperature_c": 60.0, "vibration_mm_s": 3.0, "load_pct": 60.0, "runtime_hours": 10000}
HAUSSES = {"temperature_c": 10, "vibration_mm_s": 2, "load_pct": 20, "runtime_hours": 5000}


@pytest.fixture
def model(trained_model):
    return joblib.load(trained_model / "models" / "model.joblib")


def proba(model, releve: dict) -> float:
    return float(model.predict_proba(pd.DataFrame([releve])[FEATURES])[0, 1])


def test_qualite_minimale_au_seuil_choisi(model, trained_model):
    from maintai.data import load_data, split

    _, X_test, _, y_test = split(load_data(trained_model / "sensors.csv"))
    p = model.predict_proba(X_test)[:, 1]
    m = metriques(matrice_confusion(list(y_test), list(p), get_settings().threshold))
    assert m["rappel"] >= 0.85        # au plus 15 % des pannes ratées (ADR 009)
    assert m["precision"] >= 0.45     # au moins une alerte sur deux est une vraie panne, à peu près


# Tests de comportement : direction, invariance, cas extrême.

@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(model, variable):
    # Partir de NORMAL, augmenter seulement `variable` de HAUSSES[variable] : la probabilité doit monter.
    plus_use = {**NORMAL, variable: NORMAL[variable] + HAUSSES[variable]}
    assert proba(model, plus_use) > proba(model, NORMAL)


def test_l_ordre_des_champs_ne_change_rien(model):
    # Le même relevé, avec ses champs dans l'ordre inverse : la même probabilité (pytest.approx).
    inverse = dict(reversed(list(NORMAL.items())))
    assert proba(model, inverse) == pytest.approx(proba(model, NORMAL))


def test_une_machine_tres_usee_declenche_une_alerte(model):
    # 85 °C, 9 mm/s, 95 % de charge, 19 000 h : la probabilité doit atteindre le seuil de get_settings().
    usee = {"temperature_c": 85.0, "vibration_mm_s": 9.0, "load_pct": 95.0, "runtime_hours": 19000}
    assert proba(model, usee) >= get_settings().threshold)
```

Classez les fichiers de `tests/` par niveau (un fichier peut apparaître deux fois) :

| Niveau | Fichiers |
|---|---|
| données (colonnes attendues, fichier refusé, découpage stratifié) | … |
| modèle (meilleur que la baseline, qualité minimale, direction, invariance, explications) | … |
| API (une requête HTTP, son code et sa réponse : 200, 401, 403, 422, 503) | … |
| client et interface (le client Python, l'application Streamlit) | … |
| RAG et LLM (recherche, réponses citées, injections, avec un faux LLM) | … |
| livraison (paquet, Docker, CI, fiche du modèle) | … |

La fiche `docs/model_card.md` est remplie (`tests/test_model_card.py` passe) : oui / non.

Le tag `v1.0.0` et l'image publiée sur `ghcr.io` (lien) :

…

## 5. Décision : l'ADR 009 « le seuil par le coût »

Copiez `docs/adr/000-modele.md` en `docs/adr/009-seuil-par-le-cout.md`. Les coûts retenus, le seuil choisi, ce qu'il coûte et ce qu'il change pour l'atelier (nombre d'alertes, pannes encore ratées).

## 6. Questions de compréhension

1. Le modèle a une exactitude de 0,864, exactement comme la méthode qui ne prédit jamais de panne. Est-il inutile ?
2. Un collègue propose le seuil 0,5 « parce que c'est le milieu ». Que lui répondez-vous, chiffres à l'appui ?
3. Pour ce modèle, base + contributions = logit. Pourquoi ce calcul exact ne marcherait-il pas tel quel pour une forêt aléatoire ?
4. Un test de comportement échoue après un nouvel entraînement, alors que tous les tests unitaires passent. Que s'est-il probablement passé ?

## 7. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?), tag :

…

## 8. Ce qui reste flou

…
