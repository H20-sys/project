
# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe :** G2 · **Membre :** Hiba Chefchaouni Moussaoui · **Classe :** 5IADA · **Date :** 22/12/2026

## 1. Mise en place

Avant l'implémentation des fonctionnalités du TP10, l'exécution de la suite de tests a donné :

```text
27 failed, 106 passed, 6 warnings
```

Ces échecs correspondaient notamment aux fonctionnalités et tests de comportement à compléter.

Après les trois sprints, l'exécution finale a donné :

```text
133 passed, 6 warnings in 27.75s
```

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

### Prédiction initiale

Nous prévoyons un seuil optimal inférieur à 0,30, car une panne non détectée coûte 10 000 DH, contre seulement 1 500 DH pour une fausse alerte. Il est donc économiquement préférable d'accepter davantage de fausses alertes pour détecter plus de pannes.

### Fonctions implémentées

Les fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` ont été implémentées dans `maintai/evaluation.py`.

**Code source à insérer :** contenu réel de ces cinq fonctions, extrait de `maintai/evaluation.py`.

### Résultats de l'évaluation

```text
Seuil   VP   FP   FN   VN   Rappel  Précision   F1    Coût (DH)
0.05   132  229    4  635    0.971    0.366   0.531   383500
0.10   125  163   11  701    0.919    0.434   0.590   354500
0.15   119  119   17  745    0.875    0.500   0.636   348500
0.20   114   96   22  768    0.838    0.543   0.659   364000
0.25   108   78   28  786    0.794    0.581   0.671   397000
0.30   102   62   34  802    0.750    0.622   0.680   433000
0.35    98   53   38  811    0.721    0.649   0.683   459500
```

Le seuil théorique est de 0,130 et le seuil mesuré le moins coûteux parmi les valeurs testées est de 0,15.

### Comparaison des seuils

| Indicateur | Seuil initial | Meilleur F1 | Coût minimal |
|---|---:|---:|---:|
| Seuil | 0,30 | 0,35 | 0,15 |
| Rappel | 75,0 % | 72,1 % | 87,5 % |
| Précision | 62,2 % | 64,9 % | 50,0 % |
| F1 | 0,680 | 0,683 | 0,636 |
| Coût pour 1 000 relevés | 433 000 DH | 459 500 DH | 348 500 DH |

Le meilleur F1 ne correspond pas au coût minimal, car le F1 traite symétriquement la précision et le rappel, tandis que le coût économique distingue les conséquences d'une panne manquée et celles d'une fausse alerte.

Le passage du seuil 0,30 au seuil 0,15 réduit le coût de **84 500 DH**, soit environ **19,5 %** sur les 1 000 relevés évalués.

## 3. Sprint 2 : expliquer le modèle

### Résultats

```text
Coefficients :
temperature_c    : 1.370
vibration_mm_s   : 2.164
load_pct         : 1.248
runtime_hours    : 0.718

Importance par permutation :
temperature_c    : 0.171
vibration_mm_s   : 0.519
load_pct         : 0.162
runtime_hours    : 0.055

Relevé :
temperature_c    : 72.5
vibration_mm_s   : 6.1
load_pct         : 85.0
runtime_hours    : 15000

Base : -3.728

Contributions :
vibration_mm_s   : +3.125
temperature_c    : +1.733
load_pct         : +1.313
runtime_hours    : +0.619

Logit : +3.062
Probabilité calculée : 0.9553
Probabilité du modèle : 0.9553
```

### Analyse des importances

Les deux méthodes donnent le même classement :

1. Vibration
2. Température
3. Charge
4. Durée de fonctionnement

Ce classement est cohérent avec les résultats du modèle : la vibration constitue le facteur le plus influent, suivie de la température et de la charge.

Les coefficients représentent l'effet des variables standardisées sur le logit du modèle. L'importance par permutation mesure plutôt la diminution de performance provoquée par la perturbation d'une variable.

### Fonctions et API

Les fonctions `importance_globale` et `contributions` ont été implémentées dans `maintai/explain.py`. La route `/v1/explain` a été ajoutée dans `maintai/api/main.py`.

**Code source à insérer :** les deux fonctions et la définition réelle de la route API.

### Exemple d'explication métier

Pour un équipement présentant une température de 72,5 °C, une vibration de 6,1 mm/s, une charge de 85 % et 15 000 heures de fonctionnement, le modèle estime une probabilité de panne de **95,53 %**.

**Message au chef d'équipe :**

« Cet équipement présente un risque de panne très élevé, principalement lié à ses vibrations ; une inspection prioritaire est recommandée afin de réduire le risque d'arrêt non planifié. »

## 4. Sprint 3 : tester le comportement, documenter, livrer

### Tests de comportement

Les tests implémentés dans `tests/test_comportement.py` vérifient :

- La qualité minimale du modèle au seuil choisi.
- L'évolution du risque lorsque la température, la vibration, la charge ou les heures de fonctionnement augmentent.
- L'invariance des prédictions lorsque l'ordre des champs change.
- La génération d'une alerte pour un équipement présentant des signes d'usure extrêmes.

**Code source à insérer :** contenu réel de `tests/test_comportement.py`.

Les sept tests de comportement ont réussi.

### Classification des tests

| Niveau | Fichiers |
|---|---|
| Données | `test_data.py`, `test_train.py` |
| Modèle | `test_train.py`, `test_comportement.py`, `test_evaluation.py`, `test_explain.py` |
| API | `test_api.py`, `test_security.py`, `test_explain_api.py`, `test_assistant_api.py` |
| Client et interface | `test_client.py`, `test_ui.py`, `test_cli.py` |
| RAG et LLM | `test_rag.py`, `test_answer.py`, `test_llm.py`, `test_securite_rag.py` |
| Livraison | `test_package.py`, `test_docker.py`, `test_ci.py`, `test_model_card.py` |

La fiche `docs/model_card.md` est remplie et les cinq tests correspondants réussissent.

**Version publiée :** `v1.0.0`

**Image Docker :** `ghcr.io/h20-sys/maintai:v1.0.0`

La CI GitHub a validé les tests et la construction de l'image Docker. Le journal GitHub Actions confirme également la publication de l'image dans GitHub Container Registry.

## 5. Décision : ADR 009 — Le seuil par le coût

Le choix du seuil d'alerte repose sur la minimisation du coût économique des décisions.

Hypothèses :

- Coût d'une panne manquée : 10 000 DH.
- Coût d'une fausse alerte : 1 500 DH.
- Seuil initial : 0,30.
- Seuil retenu : 0,15.

Avec le seuil initial, le système produisait 164 alertes, dont 62 fausses alertes, et manquait 34 pannes.

Avec le seuil retenu, il produit 238 alertes, dont 119 fausses alertes, et manque 17 pannes.

La nouvelle politique augmente donc le nombre total d'alertes de 74, mais réduit de moitié le nombre de pannes non détectées.

Le coût total passe de 433 000 DH à 348 500 DH.

Cette décision améliore la prévention des pannes, au prix d'un volume d'inspections plus élevé. Le seuil devra être réévalué si les coûts réels, la distribution des données ou les performances du modèle évoluent.

## 6. Questions de compréhension

### 1. Une exactitude identique à la baseline signifie-t-elle que le modèle est inutile ?

Non. La baseline qui ne prédit jamais de panne obtient une exactitude de 86,4 %, car 86,4 % des relevés ne correspondent pas à une panne. Toutefois, elle ne détecte aucune panne.

Notre modèle conserve une exactitude de 86,4 % tout en détectant 87,5 % des pannes au seuil de 0,15. Il présente donc un intérêt opérationnel important malgré une exactitude identique.

### 2. Pourquoi ne pas utiliser le seuil 0,5 ?

Le seuil 0,5 n'est pas nécessairement optimal. Avec ce seuil, le modèle manque 58 pannes et génère 28 fausses alertes, pour un coût total de 622 000 DH.

Avec le seuil 0,15, le coût est de 348 500 DH.

Le seuil 0,15 permet donc une économie de 273 500 DH par rapport au seuil 0,5 sur les 1 000 relevés évalués.

### 3. Pourquoi la décomposition base + contributions ne fonctionne-t-elle pas directement pour une forêt aléatoire ?

La régression logistique possède une structure additive dans l'espace des logits : chaque variable contribue au score par un coefficient multiplié par sa valeur standardisée.

Une forêt aléatoire combine plusieurs arbres de décision et leurs interactions non linéaires. Il n'existe donc pas de décomposition linéaire identique à celle de la régression logistique.

Pour expliquer ses prédictions, nous pourrions utiliser des méthodes adaptées, comme SHAP.

### 4. Pourquoi un test de comportement peut-il échouer alors que les tests unitaires passent ?

Un nouvel entraînement peut modifier les coefficients, les prédictions ou la sensibilité du modèle aux variables.

Les fonctions peuvent rester techniquement correctes, mais le modèle peut ne plus respecter certaines exigences métier, comme la monotonie du risque ou le rappel minimal.

Un tel échec peut signaler une régression du comportement du modèle, un changement dans les données ou un problème d'entraînement.

## 7. Le rendu Git

**Dépôt :** `https://github.com/H20-sys/project`

**Branche de développement :** `tp10`

**Pull Request principale :** [PR #14](https://github.com/H20-sys/project/pull/14) — fusionnée dans `main`.

**Pull Request de correction CI :** [PR #15](https://github.com/H20-sys/project/pull/15) — fusionnée dans `main`.

**Commit de livraison initiale :** `fa6327e`

**Commit de correction Docker CI :** `3cde2ae`

**Commit de fusion finale :** `de9e0ba`

**État de la CI :** verte, avec les jobs `test` et `image` réussis.

**Tag :** `v1.0.0`, associé au commit `de9e0ba`.

La version 1.0.0 est intégrée à la branche principale et son image Docker a été publiée.

## 8. Ce qui reste flou

Plusieurs questions méritent encore une étude approfondie :

- Comment ajuster automatiquement le seuil lorsque le coût des pannes ou des inspections évolue ?
- Comment vérifier que les probabilités prédites restent correctement calibrées sur des données réelles ?
- Comment interpréter les interactions entre variables avec des modèles non linéaires ?
- Comment mesurer la dérive des données et déclencher un nouvel entraînement sans dégrader les performances métier ?

Ces points constituent des pistes d'amélioration pour une future version de MaintAI.
