# Planning — du 21 au 28 décembre 2026

Le cahier des charges prévoit 8 semaines et 5 jalons. L'équipe dispose de **7 jours** et de **5 membres** :
les jalons sont resserrés, et les cinq membres travaillent en parallèle dès le premier jour grâce au contrat
d'API (modèle factice) et aux données synthétiques, qui découplent les rôles.

## Jalons

| Jalon | Date | Contenu | Validation |
|---|---|---|---|
| J1 — Cadrage | lun. 21 déc. | Dépôt, branches, CI verte, contrat OpenAPI v0, données acquises | Pipeline CI vert sur `develop` |
| J2 — Modèle de référence | mar. 22 déc. | Pipeline DVC complet, TF-IDF + régression logistique suivi dans MLflow | `dvc repro` reproduit les métriques |
| J3 — MVP intégré | jeu. 24 déc. | API sécurisée servant le modèle, interface connectée, Compose | `docker compose up` : démonstration bout en bout |
| J4 — Industrialisation | sam. 26 déc. | Registre, Nginx HTTPS, scans, tests d'intégration et de charge | Tous les critères d'acceptation cochés |
| J5 — Livraison | lun. 28 déc. | Rapport, présentation, vidéo, recette signée, tag `complaints-ml-v1.0.0` | Soutenance |

## Diagramme de Gantt

```mermaid
gantt
    title Classification de réclamations — 21 au 28 décembre 2026
    dateFormat  YYYY-MM-DD
    axisFormat  %d/%m

    section A — Données et modèle
    Acquisition, schéma, classes           :a1, 2026-12-21, 1d
    EDA, nettoyage, découpage              :a2, 2026-12-22, 1d
    Entraînement, expériences              :a3, 2026-12-22, 2d
    Évaluation, erreurs, fiche modèle      :a4, 2026-12-24, 2d
    Tests de données et de modèle          :a5, 2026-12-23, 3d

    section B — MLOps
    Dépôt, branches, CI                    :b1, 2026-12-21, 1d
    Pipeline DVC, remote                   :b2, 2026-12-22, 1d
    MLflow, registre                       :b3, 2026-12-23, 2d
    Scans de sécurité, images CI           :b4, 2026-12-25, 2d
    Documentation MLOps                    :b5, 2026-12-26, 2d

    section C — API et sécurité
    Contrat OpenAPI v0 (modèle factice)    :c1, 2026-12-21, 1d
    FastAPI, erreurs, journaux             :c2, 2026-12-22, 1d
    JWT, rôles, limitation de débit        :c3, 2026-12-23, 1d
    Chargement du champion MLflow          :c4, 2026-12-24, 1d
    Tests de sécurité, OWASP               :c5, 2026-12-25, 2d

    section D — Interface
    Client API, maquette                   :d1, 2026-12-21, 2d
    Connexion, classification              :d2, 2026-12-23, 1d
    Import / export CSV, page modèle       :d3, 2026-12-24, 2d
    Tests d'interface, recette             :d4, 2026-12-26, 2d

    section E — DevOps et qualité
    Dockerfiles                            :e1, 2026-12-21, 2d
    Compose dev et prod                    :e2, 2026-12-23, 1d
    Nginx HTTPS                            :e3, 2026-12-24, 1d
    Intégration, charge (Locust)           :e4, 2026-12-25, 2d
    Procédure de déploiement               :e5, 2026-12-26, 2d

    section Équipe
    Intégration complète                   :crit, 2026-12-25, 1d
    Rapport et présentation                :crit, 2026-12-26, 2d
    Livraison                              :milestone, 2026-12-28, 0d
```

## Priorités

Le délai impose un ordre. Les priorités 1 et 2 couvrent les critères d'acceptation du cahier des charges.

1. **Indispensable (MVP, J3)** : données réelles, TF-IDF + régression logistique et LinearSVC, DVC, MLflow,
   FastAPI + JWT, Streamlit, Docker Compose, CI.
2. **Exigé par la recette (J4)** : import/export CSV, registre `champion`, Nginx HTTPS, scans de sécurité,
   couverture ≥ 80 %, Locust, retour arrière du modèle.
3. **Bonus** : DistilBERT, boucle de réentraînement à partir des corrections.

## Rituels

- **Point quotidien** de 15 minutes à 9 h 30 : fait hier, prévu aujourd'hui, blocages.
- **Tableau Kanban** GitHub Projects : À faire, En cours, En relecture, Terminé. Une carte = une issue = une branche.
- **Démonstration** à chaque jalon, sur `develop` fusionnée dans `main`.

## Risques

| Risque | Probabilité | Impact | Parade |
|---|---|---|---|
| Source CFPB indisponible ou sans narratifs | Avérée | Élevé | Instantané figé sur Hugging Face, révision et empreintes SHA-256 épinglées ; jeu synthétique en secours |
| Délai de 7 jours | Élevée | Élevé | Contrat d'API et données synthétiques le premier jour : les 5 rôles avancent en parallèle |
| Classes déséquilibrées | Élevée | Moyen | Plafond de 25 % par classe, `class_weight="balanced"`, F1 macro |
| Membre absent | Moyenne | Moyen | Binômes : chacun connaît le travail d'un autre |
| Fuite de secret | Faible | Élevé | `.env` ignoré, gitleaks en CI, secrets générés par script |
| Conflits Git en fin de projet | Moyenne | Moyen | Branches courtes, fusions quotidiennes dans `develop` |
