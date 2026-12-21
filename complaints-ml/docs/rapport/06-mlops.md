# 6. MLOps : DVC, MLflow, intégration continue

## 6.1 Pipeline de données reproductible (DVC)

Le pipeline compte cinq étapes, déclarées dans `dvc.yaml` avec leurs dépendances (code, données,
paramètres) et leurs sorties. Tous les paramètres sont regroupés dans `params.yaml`.

```mermaid
flowchart LR
    R[data/raw/complaints.csv] --> I[ingest<br/>validation, classes]
    I --> C[clean<br/>nettoyage, doublons]
    C --> S[split<br/>70 / 15 / 15]
    S --> T[train<br/>grille, validation croisée]
    T --> E[evaluate<br/>test, erreurs, registre]
```

`dvc repro` ne relance que les étapes concernées par un changement : modifier la grille d'hyperparamètres
relance `train` et `evaluate`, mais pas le nettoyage. Les données brutes (119 Mo) et le modèle sont stockés
dans le remote DVC ; Git ne contient que leurs empreintes (`data/raw/complaints.csv.dvc`, `dvc.lock`).

| Étape | Durée mesurée (16 processeurs) |
|---|---|
| ingest + clean + split | environ 25 s |
| train (grille de 3 valeurs de C, validation croisée à 3 plis, calibration) | 2 min 49 s |
| evaluate (test, latence, enregistrement MLflow) | environ 20 s |

**Reproductibilité.** Toutes les sources d'aléa dépendent de `seed: 42`. Premier contrôle : après la
régénération des données brutes (passage des fins de ligne en LF), `dvc repro` a relancé les 5 étapes et
redonné exactement les mêmes métriques (F1 macro de test 0,829744 avant et après). **À compléter (B)** :
même contrôle sur une machine vierge, avec la sortie de `dvc metrics diff` (critère : ± 0,01).

## 6.2 Suivi des expériences (MLflow)

Chaque entraînement crée un run MLflow qui enregistre les paramètres, les métriques (validation croisée,
validation, test, latence), les artefacts (modèle, matrice de confusion, métriques par classe, erreurs) et
des tags de traçabilité : **commit Git**, **empreinte DVC des données** et MD5 du jeu d'entraînement. On sait
ainsi, pour tout modèle en production, avec quel code et quelles données il a été produit.

Douze configurations comparables, entraînées et évaluées dans les mêmes conditions, sont enregistrées par
`python -m src.experiments` (chapitre 3, tableau 3.2).

**À compléter (B)** : capture de la vue de comparaison des runs dans l'interface MLflow.

## 6.3 Registre et cycle de vie du modèle

Le registre MLflow `complaint-classifier` gère les versions par **alias** :

- `challenger` : posé automatiquement par l'étape `evaluate` si le F1 macro de test dépasse le seuil (0,75) ;
- `champion` : la version servie par l'API, posée uniquement par la **porte de qualité**.

La porte de qualité (`python -m src.registry promote`) exige : F1 macro au-dessus du seuil **et**
strictement supérieur au champion actuel ; au moins 80 % de réussite sur 50 cas de référence écrits à la
main ; 100 % d'invariance (casse, espaces, ponctuation, URL, masques, apostrophes) ; prédictions
déterministes.

**Cycle de vie démontré** sur le registre local (21 décembre 2026, sorties de `src.registry`) :

| Étape | Commande | Résultat |
|---|---|---|
| 1. Modèle de référence | `src.train` + `src.evaluate` (régression logistique, C = 3) | Version 1, F1 test 0,8260, alias `challenger` |
| 2. Promotion de la référence | `src.registry promote` | Porte franchie (50/50, invariance 100 %) : v1 `champion` |
| 3. Modèle retenu | `dvc repro` (LinearSVC calibré) | Version 2, F1 test 0,8297, alias `challenger` |
| 4. Promotion | `src.registry promote` | 0,8297 > 0,8260 : v2 `champion`, tag `previous_champion = 1` |
| 5. Retour arrière | `src.registry rollback` | `champion` : v2 -> v1 ; 13 s pour `rollback` puis `status` |
| 6. Retour à la version 2 | `src.registry promote --version 2` | v2 `champion` |

```
$ python -m src.registry rollback
INFO Alias champion : v2 -> v1
{"from": "2", "to": "1"}
$ python -m src.registry status
[{"version": "1", "aliases": ["champion"],   "f1_macro_test": "0.8260", "run_id": "2dbe682e…"},
 {"version": "2", "aliases": ["challenger"], "f1_macro_test": "0.8297", "run_id": "37854a87…"}]
```

En production, `bash scripts/reload_model.sh` fait ensuite servir la version restaurée par l'API, sans
redémarrage. Chaque version est reliée à son run, donc au commit Git et à la version des données.

**À compléter (B)** : capture de la page du modèle dans l'interface MLflow (versions et alias).

**Format du modèle.** MLflow enregistre le modèle au format **skops**, qui n'exécute pas de code
arbitraire au chargement : seuls les types déclarés (scikit-learn et le code du projet) sont admis, et
l'entraînement échoue si le modèle en contient d'autres. Le format skops sérialise un dictionnaire clé par
clé avec un coût super-linéaire : mesuré à 20 s pour 20 000 termes, l'enregistrement du vocabulaire de
200 000 termes aurait pris plus d'une heure. Le vectoriseur stocke donc son vocabulaire en une seule chaîne
(`CompactTfidfVectorizer`) : 0,4 s, avec des prédictions identiques au bit près.

## 6.4 Intégration continue (GitHub Actions)

À chaque push et pull request vers `main` et `develop` qui modifie le projet, cinq jobs s'exécutent
(workflow `complaints-ml-ci.yml`, à la racine du dépôt des TP, limité au dossier `complaints-ml/`) :

| Job | Vérifications |
|---|---|
| Lint | `ruff check`, `ruff format --check` |
| Tests | 159 tests, couverture ≥ 80 % exigée (98 % mesurés), pipeline complet sur données synthétiques |
| Sécurité | Bandit, pip-audit, Gitleaks |
| Images | Construction des 4 images, Trivy : 0 vulnérabilité critique |
| Intégration | Stack de production complète, entraînement, promotion, rechargement, smoke test, tests à travers Nginx |

La CI utilise des données synthétiques et une grille réduite (`scripts/ci_params.py`) pour tenir en quelques
minutes, **avec les mêmes seuils de qualité** : un changement qui casse le modèle casse la CI. Un second
workflow, déclenché à la main, lance le test de charge Locust.

**À compléter (B)** : capture du pipeline vert sur `main` et durée totale.
