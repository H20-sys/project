"""Configure GitHub pour le projet : libellés, jalons, issues (une par tâche) et, sur demande, protection.

Le projet vit dans le dossier complaints-ml/ du dépôt des TP (H20-sys/project), partagé avec toute la classe :
chaque issue porte le libellé « complaints-ml » et chaque jalon commence par « complaints-ml ».

Prérequis : GitHub CLI installé et connecté (`gh auth login`), branches déjà poussées.

    python scripts/github_setup.py --dry-run                                  # affiche sans rien créer
    python scripts/github_setup.py --members A=login-a B=login-b C=login-c D=login-d E=login-e

--protect ajoute un ruleset sur develop seulement (pull request relue, CI du projet verte). main reste sans
règle : elle reçoit aussi les TP de la classe, que ces vérifications bloqueraient. Il faut être administrateur
du dépôt (son propriétaire) pour créer un ruleset.

Le script est idempotent : un libellé, un jalon ou une issue qui existe déjà (même titre) est ignoré.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISSUES = ROOT / "scripts" / "github" / "issues.csv"
DEFAULT_REPO = "H20-sys/project"
PROJECT_LABEL = "complaints-ml"

# Titre affiché sur GitHub : préfixé par le nom du projet (voir milestone_title).
MILESTONES = {
    "J1": ("J1 — Cadrage", "2026-12-21", "Dépôt, branches, CI verte, contrat OpenAPI v0, données acquises"),
    "J2": ("J2 — Modèle de référence", "2026-12-22", "Pipeline DVC complet, référence suivie dans MLflow"),
    "J3": ("J3 — MVP intégré", "2026-12-24", "API sécurisée servant le modèle, interface connectée, Compose"),
    "J4": ("J4 — Industrialisation", "2026-12-26", "Registre, HTTPS, scans, intégration et charge"),
    "J5": ("J5 — Livraison", "2026-12-28", "Rapport, soutenance, recette signée, tag complaints-ml-v1.0.0"),
}
LABELS = {
    PROJECT_LABEL: "0b3d91",
    "tâche": "0e8a16",
    "bug": "d73a4a",
    "data": "1d76db",
    "model": "5319e7",
    "mlops": "fbca04",
    "api": "0052cc",
    "security": "b60205",
    "ui": "c5def5",
    "docker": "006b75",
    "test": "bfd4f2",
    "docs": "d4c5f9",
    **{f"membre-{m}": "ededed" for m in "abcde"},
}


def milestone_title(key: str) -> str:
    return f"{PROJECT_LABEL} {MILESTONES[key][0]}"


def gh(*args: str, dry_run: bool = False, capture: bool = True) -> str:
    if dry_run:
        print("gh", " ".join(args))
        return "[]"
    result = subprocess.run(["gh", *args], check=True, capture_output=capture, text=True, encoding="utf-8")
    return result.stdout if capture else ""


def setup_labels(repo: str, dry_run: bool) -> None:
    for name, color in LABELS.items():
        gh("label", "create", name, "--color", color, "--force", "--repo", repo, dry_run=dry_run)


def setup_milestones(repo: str, dry_run: bool) -> dict[str, int]:
    existing = (
        {}
        if dry_run
        else {m["title"]: m["number"] for m in json.loads(gh("api", f"repos/{repo}/milestones?state=all"))}
    )
    numbers = {}
    for key, (_, due, description) in MILESTONES.items():
        title = milestone_title(key)
        if title not in existing:
            out = gh(
                "api",
                f"repos/{repo}/milestones",
                "-f",
                f"title={title}",
                "-f",
                f"due_on={due}T23:59:59Z",
                "-f",
                f"description={description}",
                dry_run=dry_run,
            )
            existing[title] = 0 if dry_run else json.loads(out)["number"]
        numbers[key] = existing[title]
    return numbers


def setup_issues(repo: str, members: dict[str, str], dry_run: bool) -> None:
    titles = (
        set()
        if dry_run
        else {
            i["title"]
            for i in json.loads(
                gh("issue", "list", "--repo", repo, "--state", "all", "--limit", "500", "--json", "title")
            )
        }
    )
    with ISSUES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            title = f"[{row['id']}] {row['title']}"
            if title in titles:
                continue
            body = "\n\n".join(
                [
                    row["description"],
                    f"**Branche** : `{row['branch']}`",
                    f"**Responsable** : membre {row['member']} (voir complaints-ml/docs/equipe.md)",
                    "**Définition de « terminé »** : code, tests, documentation, entrée dans le rapport.",
                ]
            )
            labels = ",".join([PROJECT_LABEL, "tâche", row["labels"], f"membre-{row['member'].lower()}"])
            args = [
                "issue",
                "create",
                "--repo",
                repo,
                "--title",
                title,
                "--body",
                body,
                "--label",
                labels,
                "--milestone",
                milestone_title(row["milestone"]),
            ]
            if login := members.get(row["member"]):
                args += ["--assignee", login]
            gh(*args, dry_run=dry_run)
            print("Issue créée :", title)


RULESET_NAME = "complaints-ml-develop"


def protect_branches(repo: str, dry_run: bool) -> None:
    """Ruleset sur develop : pull request relue, CI du projet verte, ni force push ni suppression."""
    ruleset = {
        "name": RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/develop"], "exclude": []}},
        "rules": [
            {"type": "deletion"},
            {"type": "non_fast_forward"},
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 1,
                    "dismiss_stale_reviews_on_push": True,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_review_thread_resolution": True,
                },
            },
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [
                        {"context": "Lint (ruff)"},
                        {"context": "Tests et couverture"},
                        {"context": "Sécurité du code et des dépendances"},
                    ],
                },
            },
        ],
    }
    if dry_run:
        print(f"gh api repos/{repo}/rulesets (ruleset {RULESET_NAME})")
        return
    existing = [r["name"] for r in json.loads(gh("api", f"repos/{repo}/rulesets"))]
    if ruleset["name"] in existing:
        print("Ruleset déjà présent")
        return
    subprocess.run(
        ["gh", "api", "-X", "POST", f"repos/{repo}/rulesets", "--input", "-"],
        input=json.dumps(ruleset),
        check=True,
        text=True,
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=DEFAULT_REPO, help=f"propriétaire/nom (défaut : {DEFAULT_REPO})")
    parser.add_argument("--members", nargs="*", default=[], help="correspondance membre=login GitHub, ex. A=alice")
    parser.add_argument(
        "--protect", action="store_true", help="créer le ruleset de develop (administrateur du dépôt seulement)"
    )
    parser.add_argument("--dry-run", action="store_true", help="affiche les commandes sans rien créer")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # console Windows
    if not args.dry_run and shutil.which("gh") is None:
        print("GitHub CLI introuvable : https://cli.github.com puis `gh auth login`.", file=sys.stderr)
        return 1
    members = dict(m.split("=", 1) for m in args.members)
    setup_labels(args.repo, args.dry_run)
    setup_milestones(args.repo, args.dry_run)
    setup_issues(args.repo, members, args.dry_run)
    if args.protect:
        protect_branches(args.repo, args.dry_run)
    print("Configuration GitHub terminée.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
