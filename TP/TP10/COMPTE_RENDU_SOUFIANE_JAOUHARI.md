# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté · SOUFIANE JAOUHARI

**Groupe :** travail individuel  ·  **Membre :** SOUFIANE JAOUHARI  ·  **Date :** 22/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP10.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP10`)

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
29 failed, 104 passed, 332 warnings in 57.68s
```

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Avec une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH, le seuil le moins cher sera-t-il plus haut ou plus bas que 0,3 ? Pourquoi ?

Plus bas que 0,3. Une panne ratée coûte presque 7 fois plus qu'une fausse alerte : il vaut mieux alerter dès que
p × 10 000 > (1 − p) × 1 500, c'est-à-dire dès que p dépasse 1 500 / 11 500 ≈ 0,13. Je m'attends donc à un seuil
autour de 0,10 à 0,15, avec plus d'alertes qu'à 0,3 mais beaucoup moins de pannes ratées.

Vos fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    m = {"vp": 0, "fp": 0, "fn": 0, "vn": 0}
    for y, p in zip(y_vrai, proba):
        alerte = p >= seuil
        if alerte and y == 1:
            m["vp"] += 1
        elif alerte:
            m["fp"] += 1
        elif y == 1:
            m["fn"] += 1
        else:
            m["vn"] += 1
    return m

def metriques(m: dict) -> dict:
    """Rappel, précision et F1 à partir de la matrice ; 0 quand la division est impossible."""
    vp, fp, fn = m["vp"], m["fp"], m["fn"]
    rappel = vp / (vp + fn) if vp + fn else 0.0
    precision = vp / (vp + fp) if vp + fp else 0.0
    f1 = 2 * rappel * precision / (rappel + precision) if rappel + precision else 0.0
    return {"rappel": round(rappel, 3), "precision": round(precision, 3), "f1": round(f1, 3)}

def cout(m: dict, cout_panne: float, cout_alerte: float) -> float:
    """Une panne ratée coûte cout_panne ; une fausse alerte coûte cout_alerte."""
    return m["fn"] * cout_panne + m["fp"] * cout_alerte

def meilleur_seuil(lignes: list[dict]) -> dict:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    return min(lignes, key=lambda ligne: (ligne["cout"], -ligne["seuil"]))

def seuil_theorique(cout_panne: float, cout_alerte: float) -> float:
    """Le seuil qui minimise le coût si les probabilités du modèle sont justes (bien calibrées)."""
    # p × cout_panne > (1 - p) × cout_alerte  <=>  p > cout_alerte / (cout_panne + cout_alerte)
    return cout_alerte / (cout_panne + cout_alerte)
```

Sortie de `python -m maintai.evaluation` :

```
 seuil   VP   FP   FN   VN  rappel précision     F1   coût (DH)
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
Pour l'adopter : python -m maintai.train --threshold 0.15
```

| | Seuil 0,3 (avant) | Meilleur F1 | Le moins cher |
|---|---|---|---|
| seuil | 0,30 | 0,35 | 0,15 |
| rappel / précision | 0,750 / 0,622 | 0,721 / 0,649 | 0,875 / 0,500 |
| coût pour 1 000 relevés (DH) | 433 000 | 459 500 | 348 500 |

Pourquoi le seuil du meilleur F1 n'est-il pas le moins cher ?

Le F1 est la moyenne harmonique du rappel et de la précision : il traite une panne ratée et une fausse alerte comme
aussi graves. Ici une panne ratée coûte 10 000 DH et une fausse alerte 1 500 DH, soit 6,7 fois moins. Passer de 0,35
à 0,15 évite 21 pannes ratées (210 000 DH) au prix de 66 fausses alertes de plus (99 000 DH) : le F1 baisse
(0,683 → 0,636) mais le coût baisse de 111 000 DH.

## 3. Sprint 2 : expliquer le modèle

Sortie de `python -m maintai.explain` :

```
Coefficients (effet d'un écart-type sur le logit) : {'temperature_c': 1.37, 'vibration_mm_s': 2.164, 'load_pct': 1.248, 'runtime_hours': 0.718}
Importance par permutation (baisse de l'average precision) : {'temperature_c': 0.171, 'vibration_mm_s': 0.519, 'load_pct': 0.162, 'runtime_hours': 0.055}
Relevé : {'temperature_c': 72.5, 'vibration_mm_s': 6.1, 'load_pct': 85.0, 'runtime_hours': 15000}
  base (relevé moyen) : -3.728
  vibration_mm_s   +3.125
  temperature_c    +1.733
  load_pct         +1.313
  runtime_hours    +0.619
  logit = +3.062  ->  probabilité 0.9553
  le modèle donne : 0.9553
```

L'ordre des variables (coefficients, puis permutation) est-il le même ? Est-il celui que vous attendiez en lisant `maintai/dataset.py` ?

Oui, le même ordre : vibration, température, charge, heures. C'est celui de `dataset.py` une fois chaque poids multiplié
par l'écart-type de sa variable (le modèle travaille sur des variables standardisées) :
vibration 0,6 × 2,12 = 1,27 ; température 0,08 × 10 = 0,80 ; charge 0,03 × 23,1 = 0,69 ; heures 0,00008 × 5 774 = 0,46.
Les coefficients du modèle (2,16 ; 1,37 ; 1,25 ; 0,72) sont ces valeurs × 1,7 environ, à cause du passage
du bruit gaussien à l'échelle du logit. La permutation creuse l'écart : la vibration compte 3 fois plus que la température.

Vos fonctions `importance_globale`, `contributions` et la route `/v1/explain` :

```python
def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    clf = model.named_steps["clf"]
    return {f: round(float(c), 3) for f, c in zip(FEATURES, clf.coef_[0])}

def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    z = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]
    contrib = {f: float(c * v) for f, c, v in zip(FEATURES, clf.coef_[0], z)}
    base = float(clf.intercept_[0])
    logit = base + sum(contrib.values())
    probabilite = 1 / (1 + math.exp(-logit))
    triees = dict(sorted(contrib.items(), key=lambda kv: abs(kv[1]), reverse=True))
    return {
        "base": round(base, 3),
        "contributions": {f: round(v, 3) for f, v in triees.items()},
        "logit": round(logit, 3),
        "probabilite": round(probabilite, 4),
    }


# maintai/api/main.py
@router.post("/explain", response_model=ExplicationOut)
def explain(reading: SensorReading) -> ExplicationOut:
    """TP10 : la probabilité, et ce que chaque variable y a contribué."""
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API",
        )
    e = contributions(predictor.model, reading.model_dump())
    return ExplicationOut(probabilite=e["probabilite"], base=e["base"], contributions=e["contributions"])
```

Un relevé de votre choix envoyé à `/v1/explain` (dans `/docs`), et ce que vous diriez au chef d'équipe en une phrase :

```
POST /v1/explain  {"temperature_c": 68.0, "vibration_mm_s": 7.5, "load_pct": 55.0, "runtime_hours": 8000}
200 {"probabilite": 0.8012, "base": -3.728,
     "contributions": {"vibration_mm_s": 4.542, "temperature_c": 1.116, "load_pct": -0.286, "runtime_hours": -0.25}}
```

Alerte à 80 % sur cette machine, presque entièrement à cause de la vibration (7,5 mm/s, plus du double de la normale) :
la charge et les heures, plutôt basses, font même baisser le risque ; il faut contrôler les roulements et l'alignement en premier.

## 4. Sprint 3 : tester le comportement, documenter, livrer

Vos tests de `tests/test_comportement.py` :

```python
@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(model, variable):
    # Direction : partir de NORMAL et n'augmenter que `variable` doit faire monter la probabilité.
    use = {**NORMAL, variable: NORMAL[variable] + HAUSSES[variable]}
    assert proba(model, use) > proba(model, NORMAL)


def test_l_ordre_des_champs_ne_change_rien(model):
    # Invariance : le même relevé, champs dans l'ordre inverse, donne la même probabilité.
    inverse = dict(reversed(list(NORMAL.items())))
    assert list(inverse) != list(NORMAL)
    assert proba(model, inverse) == pytest.approx(proba(model, NORMAL))


def test_une_machine_tres_usee_declenche_une_alerte(model):
    tres_usee = {"temperature_c": 85.0, "vibration_mm_s": 9.0, "load_pct": 95.0, "runtime_hours": 19000}
    assert proba(model, tres_usee) >= get_settings().threshold
```

Classez les fichiers de `tests/` par niveau (un fichier peut apparaître deux fois) :

| Niveau | Fichiers |
|---|---|
| données (colonnes attendues, fichier refusé, découpage stratifié) | `test_data.py`, `test_monitoring.py` (dérive) |
| modèle (meilleur que la baseline, qualité minimale, direction, invariance, explications) | `test_train.py`, `test_evaluation.py`, `test_comportement.py`, `test_explain.py`, `test_tracking.py` |
| API (une requête HTTP, son code et sa réponse : 200, 401, 403, 422, 503) | `test_api.py`, `test_security.py`, `test_explain_api.py`, `test_assistant_api.py`, `test_monitoring.py` |
| client et interface (le client Python, l'application Streamlit) | `test_client.py`, `test_ui.py`, `test_cli.py` |
| RAG et LLM (recherche, réponses citées, injections, avec un faux LLM) | `test_llm.py`, `test_rag.py`, `test_answer.py`, `test_securite_rag.py`, `test_assistant_api.py` |
| livraison (paquet, Docker, CI, fiche du modèle) | `test_package.py`, `test_docker.py`, `test_ci.py`, `test_model_card.py` |

La fiche `docs/model_card.md` est remplie (`tests/test_model_card.py` passe) : oui (5 tests sur 5).

Le tag `v1.0.0` et l'image publiée sur `ghcr.io` (lien) :

- Tag `v1.0.0` posé sur `main` (commit `de9e0ba`), après la fusion des pull requests #14 et #15.
- CI du tag verte : tests (ruff, entraînement, pytest) puis image, avec l'étape « Publier l'image » réussie :
  https://github.com/H20-sys/project/actions/runs/51132543254
- Image : `ghcr.io/h20-sys/maintai:v1.0.0`, https://github.com/H20-sys/project/pkgs/container/maintai

## 5. Décision : l'ADR 009 « le seuil par le coût »

Copiez `docs/adr/000-modele.md` en `docs/adr/009-seuil-par-le-cout.md`. Les coûts retenus, le seuil choisi, ce qu'il coûte et ce qu'il change pour l'atelier (nombre d'alertes, pannes encore ratées).

Rédigé dans `docs/adr/009-seuil-par-le-cout.md`. En bref : panne ratée 10 000 DH, fausse alerte 1 500 DH ; seuil **0,15**
(théorique 0,130) ; 348 500 DH pour 1 000 relevés au lieu de 433 000 DH à 0,30 (-19,5 %). Pour l'atelier : 238 alertes
au lieu de 164 (+74), dont 119 fausses, et 17 pannes encore ratées au lieu de 34.

## 6. Questions de compréhension

1. Le modèle a une exactitude de 0,864, exactement comme la méthode qui ne prédit jamais de panne. Est-il inutile ?

   Non. Avec 13,6 % de pannes, l'exactitude est écrasée par les machines saines : « jamais de panne » a 86,4 % d'exactitude
   en ratant les 136 pannes (rappel 0, 1 360 000 DH pour 1 000 relevés). Au seuil 0,15 le modèle voit 119 pannes sur 136
   (rappel 0,875) pour 348 500 DH. Même exactitude, mais il échange 119 pannes évitées contre 119 fausses alertes : c'est le
   bon échange quand une panne coûte 6,7 fois plus qu'une alerte.
2. Un collègue propose le seuil 0,5 « parce que c'est le milieu ». Que lui répondez-vous, chiffres à l'appui ?

   0,5 n'est le bon seuil que si une panne ratée et une fausse alerte coûtent la même chose. À 0,5 : rappel 0,574, 58 pannes
   ratées sur 136, 622 000 DH pour 1 000 relevés. À 0,15 : 17 pannes ratées, 348 500 DH, soit 273 500 DH de moins (-44 %).
   Avec les coûts retenus, le seuil théorique est 1 500 / (10 000 + 1 500) = 0,13, bien en dessous du milieu.
3. Pour ce modèle, base + contributions = logit. Pourquoi ce calcul exact ne marcherait-il pas tel quel pour une forêt aléatoire ?

   La régression logistique est additive sur le logit : un coefficient par variable, et l'effet d'une variable ne dépend pas
   des autres. Une forêt n'a pas de coefficients (`coef_` n'existe pas) : c'est une moyenne d'arbres faits de seuils et
   d'interactions, où l'effet de la vibration dépend de la température. Il faut alors des valeurs SHAP calculées autrement
   (TreeSHAP, qui moyenne sur les combinaisons de variables), sur l'échelle de la probabilité ; la somme reste exacte,
   mais pas par « coefficient × valeur standardisée ».
4. Un test de comportement échoue après un nouvel entraînement, alors que tous les tests unitaires passent. Que s'est-il probablement passé ?

   Le code n'a pas changé, le modèle si : nouvelles données (autre version DVC, données qui ont dérivé, étiquettes
   erronées ou mal équilibrées), autres réglages (`--C`, `--model forest`) ou autre seuil. Le modèle appris viole alors un
   comportement attendu (un coefficient devenu négatif, un rappel sous 0,85). Les tests unitaires vérifient le code ; seuls les
   tests de comportement vérifient ce que le modèle a appris. C'est pour cela qu'ils tournent dans la CI après l'entraînement.

## 7. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?), tag :

- Le TP10 de l'équipe est sur `main` :
  - PR #14 `tp10` → `main`, « TP10 : evaluation economique, explicabilite, tests et livraison v1.0.0 » :
    https://github.com/H20-sys/project/pull/14 ; CI rouge après la fusion (contexte de `docker build`) ;
  - PR #15 `fix/tp10-docker-ci` → `main`, « fix(ci): corriger le contexte Docker du TP10 » :
    https://github.com/H20-sys/project/pull/15 ; CI verte.
- Mon compte rendu : branche `tp10-soufiane`, partie de `main`, commit « TP10 : compte rendu de SOUFIANE JAOUHARI »
  (fichier `TP/TP10/COMPTE_RENDU_SOUFIANE_JAOUHARI.md`).
- CI : verte sur `main` et sur le tag `v1.0.0`.
- Tag : `v1.0.0`, image `ghcr.io/h20-sys/maintai:v1.0.0`.

## 8. Ce qui reste flou

- J'ai choisi le seuil sur le jeu de test, celui qui sert aussi à mesurer les performances : les chiffres sont donc
  un peu optimistes. Je ne sais pas encore bien comment organiser un jeu de validation (ou une validation croisée)
  pour choisir le seuil sans toucher au test.
- Le seuil théorique (0,130) suppose des probabilités bien calibrées. Le seuil mesuré (0,15) en est proche, mais je
  n'ai pas vérifié la calibration du modèle (courbe de calibration) et je ne sais pas de combien elle peut le déplacer.
- Les coûts de 10 000 DH et 1 500 DH sont des hypothèses : dans un vrai atelier, je ne sais pas qui les fixe ni comment
  tenir compte d'une panne qui arrête toute une ligne.
- Pour une forêt aléatoire, je comprends pourquoi « coefficient × valeur standardisée » ne marche plus, mais je n'ai pas
  essayé TreeSHAP et je ne saurais pas encore lire ses valeurs sur l'échelle de la probabilité.
