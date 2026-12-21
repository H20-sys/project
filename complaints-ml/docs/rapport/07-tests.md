# 7. Tests et résultats chiffrés

## 7.1 Stratégie

Les tests suivent la pyramide habituelle : beaucoup de tests unitaires rapides, des tests de composants
(API, interface) sans réseau, puis quelques tests d'intégration et de charge sur la stack déployée. Tous
s'exécutent en CI ; les tests unitaires et de composants tournent aussi en local en moins de deux minutes.

| Niveau | Dossier | Tests | Ce qui est vérifié |
|---|---|---|---|
| Données et unités | `tests/unit` | 55 | Schémas pandera (le pipeline s'arrête sur une règle violée), nettoyage idempotent, découpage stratifié, quotas d'échantillonnage, vérification SHA-256, construction des modèles, sérialisation skops, pipeline complet |
| Modèle | `tests/model` | 6 | 50 cas de référence, invariance, déterminisme, porte de qualité ; un test sur le vrai modèle si présent |
| MLOps | `tests/mlops` | 6 | Cycle de vie MLflow : run, enregistrement, challenger, promotion, refus d'un modèle moins bon, retour arrière |
| API et sécurité | `tests/api` | 64 | Toutes les routes, contrat OpenAPI, 401 / 403 / 413 / 422 / 429, jetons expirés, falsifiés ou non signés, CORS, format des erreurs, journaux sans données sensibles |
| Interface | `tests/ui` | 26 | Client de l'API (messages d'erreur), écrans Streamlit (AppTest) : connexion, classification, CSV, déconnexion sur 401 |
| Intégration | `tests/integration` | 4 | À travers Nginx en HTTPS, sur la stack démarrée (CI) |
| Charge | `tests/load` | Locust | p95 < 300 ms, 0 erreur 5xx |
| **Total automatisé** | | **161** | 157 hors stack + 4 sur la stack déployée |

## 7.2 Résultats

| Indicateur | Résultat | Exigence |
|---|---|---|
| Tests exécutés hors stack | 157 réussis | Tous |
| Couverture de `src` et `api` | **98 %** | ≥ 80 % |
| Lint (`ruff`) | 0 erreur | 0 |
| F1 macro (test) | 0,830 | ≥ 0,75 ; cible 0,82 |
| Cas de référence | 50 / 50 | ≥ 80 % |
| Invariance | 100 % | 100 % |
| Latence du modèle seul (p50 / p95) | 5,2 / 6,7 ms | |
| Latence de l'API (requête complète, sans réseau) | 7 à 8 ms | |
| Test de charge : p95 de l'API | **À compléter (E)** | < 300 ms |
| Test de charge : erreurs 5xx | **À compléter (E)** | 0 |
| Scans : vulnérabilités critiques | **À compléter (B)** | 0 |

## 7.3 Tests du modèle

Les métriques globales ne suffisent pas : un modèle peut gagner un point de F1 tout en devenant fragile. Trois
familles de tests comportementaux complètent l'évaluation :

- **cas de référence** : 50 réclamations écrites à la main, au moins 7 par classe, dont la catégorie ne fait
  aucun doute pour un humain (`data/reference/golden_cases.csv`) ;
- **invariance** : 10 variantes de chaque cas (majuscules, minuscules, espaces, ponctuation retirée ou
  ajoutée, URL ajoutée, masques `XXXX`, apostrophes typographiques) doivent donner la même prédiction ;
- **déterminisme** : deux appels successifs donnent exactement les mêmes probabilités.

Ces tests sont aussi la porte de qualité du registre (chapitre 6) : un modèle qui les échoue n'est jamais
promu.

## 7.4 Test de charge

Le scénario Locust (`tests/load/locustfile.py`) simule des agents qui se connectent, puis enchaînent des
classifications unitaires (10 requêtes sur 11) et des consultations du modèle (1 sur 11). Le test échoue si le p95
dépasse 300 ms ou si une seule erreur 5xx apparaît.

```bash
locust -f tests/load/locustfile.py --headless -u 20 -r 5 -t 5m --host https://localhost --html rapport.html
```

**À compléter (E)** : tableau des résultats (requêtes par seconde, p50, p95, p99, erreurs) et graphique
du rapport HTML.

## 7.5 Recette

La recette de l'interface est déroulée par une personne extérieure à l'équipe, avec la grille
[docs/recette.md](../recette.md) (12 étapes, de la connexion à l'export CSV). **À compléter (D)** : résultat
et remarques du testeur.
