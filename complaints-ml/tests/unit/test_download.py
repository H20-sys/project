import hashlib

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src import download, synthetic
from src.download import compute_quotas


def test_quotas_respect_total_cap_and_availability():
    counts = {"big": 600_000, "mid": 100_000, "small": 3_000}
    quotas = compute_quotas(counts, total=100_000, max_share=0.5)
    assert quotas["big"] == 50_000  # plafond
    assert sum(quotas.values()) == 100_000
    assert all(quotas[c] <= counts[c] for c in counts)
    # Au-delà du plafond, le reliquat est réparti proportionnellement à la disponibilité.
    assert abs(quotas["mid"] / quotas["small"] - 100_000 / 3_000) < 1


def test_quotas_redistribute_leftover():
    quotas = compute_quotas({"a": 10, "b": 1000}, total=200, max_share=1.0)
    assert sum(quotas.values()) == 200
    assert quotas["a"] <= 10
    assert quotas["b"] >= 190


def test_quotas_total_larger_than_available():
    assert compute_quotas({"a": 5, "b": 5}, total=100, max_share=1.0) == {"a": 5, "b": 5}


def test_quotas_empty():
    assert compute_quotas({}, 10, 0.5) == {}


def test_synthetic_generate_is_deterministic():
    first, second = synthetic.generate(70, seed=3), synthetic.generate(70, seed=3)
    pd.testing.assert_frame_equal(first, second)
    assert set(first["product"]) == set(synthetic.PRODUCTS.values())
    assert list(first.columns) == ["complaint_id", "date_received", "product", "text"]


def test_run_synthetic(params):
    stats = download.run(params, source="synthetic", sample_size=140)
    assert stats["rows"] == 140
    assert pd.read_csv(params["download"]["output"]).shape == (140, 4)


def test_run_unknown_source(params):
    with pytest.raises(ValueError, match="Source inconnue"):
        download.run(params, source="ftp")


def write_shard(path, rows):
    table = pa.table(
        {
            "Complaint ID": [r[0] for r in rows],
            "Date received": ["2024-01-01"] * len(rows),
            "Product": [r[1] for r in rows],
            "Consumer complaint narrative": [r[2] for r in rows],
            "Company": ["ACME"] * len(rows),
        }
    )
    pq.write_table(table, path)


@pytest.fixture
def fake_hf(params, tmp_path):
    """Deux fichiers Parquet au format Hugging Face, déjà présents dans le cache (pas de réseau)."""
    cache = tmp_path / "cache"
    cache.mkdir()
    rows_a = [(i, "Mortgage", f"My mortgage servicer problem number {i}") for i in range(40)]
    rows_b = [(100 + i, "Debt collection", f"A debt collector called me again {i}") for i in range(30)]
    rows_b += [
        (200, "Other financial service", "Excluded product text here"),
        (201, "Mortgage", None),
        (202, "Mortgage", "tiny"),
    ]
    write_shard(cache / "a.parquet", rows_a)
    write_shard(cache / "b.parquet", rows_b)
    params["download"].update(
        source="huggingface",
        cache_dir=str(cache),
        hf_files={"x/a.parquet": "", "x/b.parquet": ""},
        sample_size=50,
        max_class_share=0.6,
    )
    return params


def test_sample_huggingface_stratified(fake_hf):
    df = download.sample_huggingface(fake_hf)
    assert list(df.columns) == ["complaint_id", "date_received", "product", "text"]
    assert len(df) == 50
    counts = df["product"].value_counts().to_dict()
    assert set(counts) == {"Mortgage", "Debt collection"}
    assert max(counts.values()) <= 30  # plafond : 60 % de 50
    assert df["complaint_id"].is_unique
    assert 200 not in set(df["complaint_id"])  # produit exclu
    assert not set(df["complaint_id"]) & {201, 202}  # texte absent ou trop court


def test_sample_huggingface_is_deterministic(fake_hf):
    pd.testing.assert_frame_equal(download.sample_huggingface(fake_hf), download.sample_huggingface(fake_hf))


def test_ensure_files_checks_sha256(fake_hf):
    cfg = fake_hf["download"]
    cfg["hf_files"] = {"x/a.parquet": "0" * 64}
    with pytest.raises(ValueError, match="SHA-256"):
        download.ensure_files(cfg)


def test_ensure_files_downloads_missing(fake_hf, tmp_path, monkeypatch):
    cfg = fake_hf["download"]
    content = b"parquet-bytes"
    cfg["hf_files"] = {"x/new.parquet": hashlib.sha256(content).hexdigest()}
    calls = []

    def fake_retrieve(url, target):
        calls.append(url)
        target.write_bytes(content)

    monkeypatch.setattr(download.urllib.request, "urlretrieve", fake_retrieve)
    paths = download.ensure_files(cfg)
    assert paths[0].read_bytes() == content
    assert calls[0].startswith("https://huggingface.co/datasets/") and "x/new.parquet" in calls[0]
