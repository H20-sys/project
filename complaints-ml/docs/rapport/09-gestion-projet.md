# 9. Gestion de projet

## 9.1 Adaptation du cahier des charges

| | Cahier des charges | Projet réel |
|---|---|---|
| Équipe | 4 membres | 5 membres |
| Durée | 8 semaines | 7 jours (21 au 28 décembre 2026) |
| Jalons | 5, sur 8 semaines | 5, resserrés (J1 le 21, J5 le 28) |
| Rôles | A données, B MLOps, C backend, D interface et déploiement | Rôle D séparé en D (interface) et E (DevOps et qualité) |

Pour tenir le délai, l'équipe a **découplé** les rôles dès le premier jour : le contrat d'API avec un modèle
factice a débloqué l'interface et les tests de sécurité, et le générateur de données synthétiques a débloqué
la CI et le pipeline avant que les données réelles soient prêtes. Les cinq membres ont ainsi travaillé en
parallèle dès J1.

## 9.2 Répartition et organisation

| Membre | Rôle | Binôme |
|---|---|---|
| A — _à compléter_ | Données et modèle, rédacteur en chef du rapport | B |
| B — _à compléter_ | MLOps et chef de projet | A |
| C — _à compléter_ | Backend et sécurité | E |
| D — _à compléter_ | Interface | C |
| E — _à compléter_ | DevOps et qualité | D |

- **Dépôt Git unique**, branches `main` (livrable, protégée) et `develop` (intégration), une branche par tâche
  (`feature/c-jwt-security`, `test/a-data-model`…), soit 25 branches de tâches réparties entre les cinq
  membres ([docs/equipe.md](../equipe.md)).
- **Pull requests** relues par le binôme, fusionnées seulement avec une CI verte.
- **Kanban** GitHub Projects : une issue par tâche, rattachée à un jalon et à une branche
  (`scripts/github_setup.py` crée les 26 issues et les 5 jalons).
- **Conventional Commits** et définition de « terminé » commune : code, tests, documentation, entrée dans le
  rapport ([CONTRIBUTING.md](../../CONTRIBUTING.md)).

## 9.3 Planning prévu et réel

Le planning prévu est dans [docs/planning.md](../planning.md) (diagramme de Gantt par membre).

| Jalon | Prévu | Réel | Écart et explication |
|---|---|---|---|
| J1 — Cadrage | 21 déc. | **À compléter** | |
| J2 — Modèle de référence | 22 déc. | **À compléter** | |
| J3 — MVP intégré | 24 déc. | **À compléter** | |
| J4 — Industrialisation | 26 déc. | **À compléter** | |
| J5 — Livraison | 28 déc. | **À compléter** | |

## 9.4 Difficultés rencontrées

| Difficulté | Effet | Solution |
|---|---|---|
| Le CFPB ne publie plus les narratifs (août 2026) et refuse les accès automatisés | Plus de texte à classer avec la source officielle | Instantané public figé, révision et empreintes épinglées ([ADR 001](../adr/001-source-des-donnees.md)) |
| Un téléchargement interrompu a corrompu un fichier source | Erreur de lecture du parquet | Vérification SHA-256 systématique des fichiers |
| Sérialisation skops du vocabulaire très lente (plus d'une heure estimée) | Entraînement bloqué à l'enregistrement MLflow | Vocabulaire stocké en une seule chaîne : 0,4 s, prédictions identiques |
| DVC coupe les clés YAML trop longues dans `dvc.lock` | `dvc.lock` illisible | Table des classes réécrite avec des clés courtes |
| Délai d'une semaine | Risque de travail séquentiel | Contrat d'API et données synthétiques dès J1 |
| **À compléter par l'équipe** | | |

## 9.5 Bilan de l'organisation

**À compléter (B)** : ce qui a bien fonctionné, ce que l'équipe changerait (rituels, revues, découpage).
