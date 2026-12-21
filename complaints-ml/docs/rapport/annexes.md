# Annexes

## A. Contrat OpenAPI

Le contrat complet est versionné dans [docs/openapi.json](../openapi.json) ; il est vérifié par la CI à
chaque modification. Résumé des routes : chapitre 5, tableau 5.1.

## B. Captures de l'interface

**À compléter (D)** : écran de connexion, classification d'une réclamation (classe, confiance, 3 classes),
signalement d'une erreur, import CSV avec barre de progression, résultats et export, page Modèle, message
de session expirée.

## C. Comparaison des runs MLflow

Tableau 3.2 (chapitre 3) : 12 configurations, générées par `python -m src.experiments` et exportées dans
`reports/experiments.json`. **À compléter (B)** : capture de la vue de comparaison MLflow (graphique F1 macro
en fonction du modèle et de la représentation).

## D. Paramètres

`params.yaml` (version livrée) : graine, échantillonnage, regroupement des classes, nettoyage, découpage,
grille d'hyperparamètres, seuils de qualité, configuration MLflow.

## E. Grille de recette signée

[docs/recette.md](../recette.md), à joindre signée.

## F. Décisions d'architecture

- [ADR 001 — Source des données : instantané figé des réclamations CFPB](../adr/001-source-des-donnees.md)
