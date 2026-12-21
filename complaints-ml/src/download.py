"""Constitution du fichier brut data/raw/complaints.csv (versionné ensuite avec `dvc add`).

Deux sources :
- huggingface : instantané CFPB avec textes (CC0), révision figée dans params.yaml.
  Échantillon stratifié de `sample_size` textes, avec un plafond par classe.
- synthetic   : petit jeu généré, pour la CI et les tests hors ligne.

Usage : python -m src.download [--source synthetic] [--sample-size 20000]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from src import synthetic
from src.config import class_mapping, ensure_parent, load_params, project_path
from src.schema import RAW_COLUMNS

logger = logging.getLogger(__name__)

HF_URL = "https://huggingface.co/datasets/{dataset}/resolve/{revision}/{file}"
COL_ID, COL_DATE, COL_PRODUCT, COL_TEXT = (
    "Complaint ID",
    "Date received",
    "Product",
    "Consumer complaint narrative",
)
BATCH_SIZE = 50_000


def compute_quotas(counts: dict[str, int], total: int, max_share: float) -> dict[str, int]:
    """Nombre de textes à tirer par classe.

    Répartition proportionnelle à la disponibilité, chaque classe plafonnée à
    `max_share` du total et à ce qui existe ; le reliquat est redistribué aux
    autres classes (remplissage itératif).
    """
    if not counts:
        return {}
    total = min(total, sum(counts.values()))
    cap = max(1, int(max_share * total))
    quotas = {c: 0 for c in counts}
    open_classes = set(counts)
    remaining = total
    while remaining > 0 and open_classes:
        weight = sum(counts[c] for c in open_classes)
        allocated = 0
        for c in sorted(open_classes):
            share = int(remaining * counts[c] / weight)
            limit = min(cap, counts[c]) - quotas[c]
            take = min(max(share, 1), limit, remaining - allocated)
            quotas[c] += take
            allocated += take
        remaining -= allocated
        open_classes = {c for c in open_classes if quotas[c] < min(cap, counts[c])}
        if allocated == 0:
            break
    return quotas


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_files(cfg: dict) -> list[Path]:
    """Télécharge les fichiers Parquet manquants dans data/external et vérifie leur SHA-256."""
    cache = project_path(cfg["cache_dir"])
    cache.mkdir(parents=True, exist_ok=True)
    paths = []
    for file, expected in cfg["hf_files"].items():
        path = cache / Path(file).name
        if not path.exists():
            url = HF_URL.format(dataset=cfg["hf_dataset"], revision=cfg["hf_revision"], file=file)
            if not url.startswith("https://"):
                raise ValueError(f"URL non HTTPS refusée : {url}")
            logger.info("Téléchargement de %s", url)
            tmp = path.with_suffix(".part")
            urllib.request.urlretrieve(url, tmp)  # noqa: S310  # nosec B310 - URL https vérifiée ci-dessus
            tmp.rename(path)
        if expected and sha256(path) != expected:
            raise ValueError(f"Empreinte SHA-256 inattendue pour {path} : supprimez-le et relancez.")
        paths.append(path)
    return paths


def _iter_batches(paths: list[Path], columns: list[str]):
    for path in paths:
        yield from pq.ParquetFile(path).iter_batches(batch_size=BATCH_SIZE, columns=columns)


def _with_text(batch: pa.RecordBatch, min_length: int) -> pa.RecordBatch:
    text = batch.column(COL_TEXT)
    keep = pc.fill_null(pc.greater_equal(pc.utf8_length(pc.utf8_trim_whitespace(text)), min_length), False)
    return batch.filter(keep)


def sample_huggingface(params: dict, sample_size: int | None = None) -> pd.DataFrame:
    """Deux passes en flux sur les fichiers Parquet, pour ne jamais tout charger en mémoire."""
    cfg = params["download"]
    mapping = class_mapping(params)
    min_length = params["ingest"]["min_text_length"]
    paths = ensure_files(cfg)

    # Passe 1 : identifiant et classe des réclamations exploitables.
    ids, labels = [], []
    for batch in _iter_batches(paths, [COL_ID, COL_PRODUCT, COL_TEXT]):
        batch = _with_text(batch, min_length)
        products = batch.column(COL_PRODUCT).to_pylist()
        for cid, product in zip(batch.column(COL_ID).to_pylist(), products, strict=True):
            label = mapping.get(product)
            if label is not None and cid is not None:
                ids.append(cid)
                labels.append(label)
    index = pd.DataFrame({"id": ids, "label": labels}).drop_duplicates("id")
    counts = index["label"].value_counts().to_dict()
    quotas = compute_quotas(counts, sample_size or cfg["sample_size"], cfg["max_class_share"])
    logger.info("Disponible par classe : %s", counts)
    logger.info("Quotas : %s", quotas)

    rng = np.random.default_rng(params["seed"])
    chosen = []
    for label, quota in sorted(quotas.items()):
        pool = np.sort(index.loc[index["label"] == label, "id"].to_numpy())
        chosen.append(rng.choice(pool, size=quota, replace=False))
    selected = pa.array(np.concatenate(chosen), type=pa.int64())

    # Passe 2 : textes des réclamations retenues.
    frames = []
    for batch in _iter_batches(paths, [COL_ID, COL_DATE, COL_PRODUCT, COL_TEXT]):
        ids_col = pc.cast(batch.column(COL_ID), pa.int64())
        keep = pc.is_in(ids_col, value_set=selected)
        part = batch.filter(keep)
        if part.num_rows:
            frames.append(part.to_pandas())
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(
        columns={COL_ID: "complaint_id", COL_DATE: "date_received", COL_PRODUCT: "product", COL_TEXT: "text"}
    )
    df = df.drop_duplicates("complaint_id").sort_values("complaint_id")
    return df[RAW_COLUMNS].reset_index(drop=True)


def run(params: dict | None = None, source: str | None = None, sample_size: int | None = None) -> dict:
    params = params or load_params()
    cfg = params["download"]
    source = source or cfg["source"]
    if source == "synthetic":
        df = synthetic.generate(sample_size or cfg["synthetic_size"], seed=params["seed"])
    elif source == "huggingface":
        df = sample_huggingface(params, sample_size)
    else:
        raise ValueError(f"Source inconnue : {source}")
    output = ensure_parent(project_path(cfg["output"]))
    df.to_csv(output, index=False, lineterminator="\n")  # LF : même empreinte DVC sous Windows et Linux
    stats = {"source": source, "rows": len(df), "products": df["product"].value_counts().to_dict()}
    logger.info("%s lignes écrites dans %s", len(df), output)
    return stats


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=["huggingface", "synthetic"])
    parser.add_argument("--sample-size", type=int)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(source=args.source, sample_size=args.sample_size), indent=2))


if __name__ == "__main__":
    main()
