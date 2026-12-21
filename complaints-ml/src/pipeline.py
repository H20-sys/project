"""Les 5 étapes de dvc.yaml en une commande, pour la CI ou une machine sans DVC.

    python -m src.pipeline

Sur un poste de l'équipe, préférer `dvc repro` : DVC ne relance que les étapes modifiées.
"""

from __future__ import annotations

import json
import logging

from src import cleaning, evaluate, ingest, split, train
from src.config import load_params

STAGES = {
    "ingest": ingest.run,
    "clean": cleaning.run,
    "split": split.run,
    "train": train.run,
    "evaluate": evaluate.run,
}


def run(params: dict | None = None) -> dict:
    params = params or load_params()
    return {name: stage(params) for name, stage in STAGES.items()}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run()["evaluate"], indent=2))
