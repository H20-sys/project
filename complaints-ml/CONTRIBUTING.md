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
- `develop` est fusionnée dans `main` à chaque jalon, avec un tag préfixé par le nom du projet
  (`complaints-ml-v0.1.0`, `complaints-ml-v0.5.0`, `complaints-ml-v1.0.0`) : les tags `v*` du dépôt sont
  ceux des TP, et ils publient l'image MaintAI.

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
- Remplir le modèle de description du projet : ajouter `?template=complaints-ml.md` à l'adresse de la pull
  request (modèle `.github/PULL_REQUEST_TEMPLATE/complaints-ml.md`, à la racine du dépôt).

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

## Le projet dans le dépôt des TP

Le projet est le dossier `complaints-ml/` du dépôt [H20-sys/project](https://github.com/H20-sys/project),
partagé avec les TP de la classe. Conséquences :

- Toutes les commandes du projet se lancent **dans `complaints-ml/`** (`cd project/complaints-ml`).
- Les workflows sont à la racine du dépôt : `.github/workflows/complaints-ml-ci.yml` et
  `complaints-ml-load-test.yml`. Ils ne se déclenchent que si `complaints-ml/` change.
- Les tags du projet commencent par `complaints-ml-` ; ne jamais créer de tag `v*` (réservé aux TP).
- `main` reçoit aussi les TP : on n'y pousse jamais directement, seule la fusion de jalon `develop` -> `main`
  (faite par B) y arrive.
- Les issues du projet portent le libellé `complaints-ml` ; les jalons commencent par `complaints-ml`.

## Mise en ligne initiale (B, une seule fois)

Le dépôt local contient déjà `main`, `develop`, les branches de tâches et les tags du projet. Pour les publier :

1. Pousser les branches et les tags du projet :

   ```bash
   git push origin main develop
   git push origin $(git for-each-ref --format='%(refname:short)' refs/heads/feature refs/heads/test refs/heads/docs refs/heads/fix)
   git push origin complaints-ml-v0.1.0 complaints-ml-v0.5.0
   ```

2. Vérifier que les 4 autres membres sont collaborateurs du dépôt (*Settings > Collaborators*, propriétaire).
3. Créer libellés, jalons et issues (GitHub CLI, `gh auth login`) :

   ```bash
   python scripts/github_setup.py --dry-run      # vérifier d'abord
   python scripts/github_setup.py --members A=<login> B=<login> C=<login> D=<login> E=<login>
   ```

4. Partager les données : configurer le remote DVC partagé ([docs/mlops.md](docs/mlops.md)) puis `dvc push`.

Chaque membre clone ensuite le dépôt, entre dans `complaints-ml/`, lance `dvc pull` et travaille sur ses
branches ([docs/equipe.md](docs/equipe.md)).

## Protection de `develop` (propriétaire du dépôt)

Une règle ne peut être créée que par l'administrateur du dépôt : `python scripts/github_setup.py --protect`,
ou sur GitHub *Settings > Rules > Rulesets > New branch ruleset*, cible `develop` :

- Require a pull request before merging, 1 approbation ;
- Require status checks to pass : `Lint (ruff)`, `Tests et couverture`, `Sécurité du code et des dépendances` ;
- Require conversation resolution ;
- Block force pushes, restrict deletions.

`main` n'a pas cette règle : les vérifications du projet ne tournent pas sur les pull requests des TP, qui
resteraient bloquées en attente.
