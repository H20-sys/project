"""Écrit params.ci.yaml : params.yaml avec données synthétiques et grille réduite, pour la CI.

    python scripts/ci_params.py && COMPLAINTS_PARAMS=params.ci.yaml python -m src.pipeline

Les seuils de qualité (F1, cas de référence, invariance) restent ceux de params.yaml.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    params = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))
    params["download"].update(source="synthetic", synthetic_size=6000)
    params["train"].update(cv_folds=2, n_jobs=2, grid={"clf__C": [0.3, 1.0]})
    params["train"]["tfidf"]["max_features"] = 20000
    params["train"]["tfidf"]["min_df"] = 2
    (ROOT / "params.ci.yaml").write_text(
        yaml.safe_dump(params, allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n"
    )
    print("params.ci.yaml écrit")


if __name__ == "__main__":
    main()
