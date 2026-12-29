import pandas as pd
import pytest

from src.split import stratified_split


def frame(n_per_class: int = 100) -> pd.DataFrame:
    labels = ["a", "b", "c", "d"]
    rows = [
        {"complaint_id": i * 10 + j, "label": label, "text": f"text {i} {label}"}
        for j, label in enumerate(labels)
        for i in range(n_per_class)
    ]
    return pd.DataFrame(rows)


def test_split_proportions_and_disjoint():
    parts = stratified_split(frame(), 0.70, 0.15, 0.15, seed=42)
    sizes = {k: len(v) for k, v in parts.items()}
    assert sizes == {"train": 280, "val": 60, "test": 60}
    ids = [set(p["complaint_id"]) for p in parts.values()]
    assert not (ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])


def test_split_is_stratified():
    parts = stratified_split(frame(), 0.70, 0.15, 0.15, seed=42)
    for part in parts.values():
        shares = part["label"].value_counts(normalize=True)
        assert shares.max() - shares.min() < 0.02


def test_split_is_deterministic():
    first = stratified_split(frame(), 0.70, 0.15, 0.15, seed=7)
    second = stratified_split(frame(), 0.70, 0.15, 0.15, seed=7)
    for name in first:
        pd.testing.assert_frame_equal(first[name], second[name])


def test_split_rejects_bad_proportions():
    with pytest.raises(ValueError, match="sommer à 1"):
        stratified_split(frame(), 0.7, 0.2, 0.2, seed=1)
