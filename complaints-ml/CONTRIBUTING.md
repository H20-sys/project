# Contribuer au projet

Règles communes aux cinq membres. Elles s'appliquent dès la première pull request.

## Branches

```
main        version livrable, protégée : on n'y pousse jamais directement
 └─ develop intégration continue du travail de l'équipe, protégée
     ├─ feature/<membre>-<tâche>   nouvelle fonctionnalité   ex. feature/c-jwt-security
     ├─ test/<membre>-<tâche>      tests                     ex. test/c-api-security
     ├─ docs/<membre>-<tâche>      documentation             ex. docs/e-deployment
     └─ fix/<membre>-<sujet>       correction                ex. fix/d-csv-encoding
```

- Une branche par tâche, partie de `develop` à jour, de courte durée (un à deux jours au plus).
- La lettre du membre (a, b, c, d, e) suit le tableau de [docs/equipe.md](docs/equipe.md).
- `develop` est fusionnée dans `main` à chaque jalon, avec un tag (`v0.1.0`, `v0.5.0`, `v1.0.0`).

```bash
git switch develop && git pull
git switch -c feature/a-model-training        # ou : git switch feature/a-model-training
# ... travail, commits ...
git push -u origin feature/a-model-training
# puis ouvrir une pull request vers develop sur GitHub
```

## Messages de commit

Format [Conventional Commits](https://www.conventionalcommits.org/fr/), en français :

```
feat(api): ajouter la limitation de débit par utilisateur
fix(ui): afficher un message clair quand l'API est indisponible
test(model): vérifier l'invariance à la casse
docs(deploiement): ajouter la procédure de retour arrière
chore(ci): épingler la version de Trivy
```

Types : `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `ci`, `perf`. Portées : `data`, `model`, `mlops`,
`api`, `security`, `ui`, `docker`, `ci`, `deploiement`, `rapport`.

## Pull requests

- Cible : `develop` (sauf fusion de jalon `develop` -> `main`, faite par B).
- Relecture obligatoire par le **binôme** (voir [docs/equipe.md](docs/equipe.md)), puis fusion par l'auteur.
- **Aucune fusion sans CI verte** : lint, tests, couverture ≥ 80 %, scans de sécurité, build des images.
- Une pull request = une tâche = une issue (`Closes #12` dans la description).
- Remplir le modèle de description (`.github/pull_request_template.md`).

## Définition de « terminé »

Une tâche est terminée quand les quatre éléments existent :

1. le **code**, formaté et vérifié par `ruff` ;
2. les **tests**, verts en local et en CI ;
3. la **documentation** (docstring, README ou `docs/`) ;
4. l'**entrée dans le rapport** (`docs/rapport/`), même courte.

## Avant de pousser

```bash
ruff format src api ui tests scripts
ruff check src api ui tests scripts
pytest                       # ou : pytest -m "not slow" pour aller plus vite
python -m api.export_openapi # si l'API a changé : le contrat docs/openapi.json est versionné
```

## Secrets et données

- Jamais de mot de passe, de clé ni de jeton dans le code ou dans Git : uniquement dans `.env` (ignoré).
- Jamais de données dans Git : `dvc add` puis `dvc push`, seul le fichier `.dvc` est versionné.
- Aucun texte de réclamation dans les journaux.

## Protection des branches (à configurer une fois par B)

Sur GitHub : *Settings > Branches > Add branch ruleset*, pour `main` et `develop` :

- Require a pull request before merging, 1 approbation ;
- Require status checks to pass : `Lint (ruff)`, `Tests et couverture`, `Sécurité du code et des dépendances` ;
- Require conversation resolution ;
- Block force pushes, restrict deletions.
