"""Porte de qualité d'un modèle candidat (section 8 du cahier des charges).

Un modèle ne devient « champion » que si :
- son F1 macro sur le jeu de test dépasse le seuil minimal ;
- il classe correctement assez de cas du jeu de référence (50 cas écrits à la main) ;
- sa prédiction ne change pas avec la casse, la ponctuation ou les espaces ;
- deux prédictions successives sont identiques (déterminisme).
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from src.config import project_path

_PUNCT = re.compile(r"[^\w\s]")


def variants(text: str) -> list[str]:
    """Variantes qui ne doivent pas changer la classe prédite."""
    return [
        text.upper(),
        text.lower(),
        text.title(),
        _PUNCT.sub("", text),
        f"{text} !!!",
        f"  {text.replace(' ', '   ')}  ",
        text.replace(".", " ; "),
        f"{text} https://example.com/case/12345",
        f"XXXX XXXX {text} XXXX",
        text.replace("'", "\u2019"),
    ]


@dataclass
class QualityReport:
    f1_macro: float
    golden_accuracy: float
    invariance_rate: float
    deterministic: bool
    thresholds: dict[str, float]
    failures: list[str] = field(default_factory=list)
    golden_errors: list[dict] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.failures

    def to_dict(self) -> dict:
        return {**asdict(self), "passed": self.passed}


def load_golden(path: str | None = None, params: dict | None = None) -> pd.DataFrame:
    if path is None:
        path = (params or {}).get("quality", {}).get("golden_path", "data/reference/golden_cases.csv")
    return pd.read_csv(project_path(path))


def invariance_rate(model, texts: list[str]) -> float:
    base = model.predict(texts)
    total = agree = 0
    for text, expected in zip(texts, base, strict=True):
        preds = model.predict(variants(text))
        agree += int(np.sum(preds == expected))
        total += len(preds)
    return agree / total if total else 1.0


def is_deterministic(model, texts: list[str]) -> bool:
    first = model.predict_proba(texts)
    second = model.predict_proba(texts)
    return bool(np.array_equal(first, second)) and bool(np.array_equal(model.predict(texts), model.predict(texts)))


def check(
    model,
    test_df: pd.DataFrame,
    golden_df: pd.DataFrame,
    *,
    min_f1: float,
    min_golden_accuracy: float,
    min_invariance: float = 1.0,
) -> QualityReport:
    test_pred = model.predict(test_df["text"].tolist())
    f1 = float(f1_score(test_df["label"], test_pred, average="macro"))
    golden_texts = golden_df["text"].tolist()
    golden_pred = model.predict(golden_texts)
    golden_ok = golden_pred == golden_df["label"].to_numpy()
    report = QualityReport(
        f1_macro=f1,
        golden_accuracy=float(golden_ok.mean()),
        invariance_rate=invariance_rate(model, golden_texts),
        deterministic=is_deterministic(model, golden_texts),
        thresholds={
            "min_f1_macro": min_f1,
            "min_golden_accuracy": min_golden_accuracy,
            "min_invariance_rate": min_invariance,
        },
        golden_errors=[
            {"text": t[:120], "expected": e, "predicted": str(p)}
            for t, e, p, ok in zip(golden_texts, golden_df["label"], golden_pred, golden_ok, strict=True)
            if not ok
        ],
    )
    if report.f1_macro < min_f1:
        report.failures.append(f"F1 macro {report.f1_macro:.4f} < {min_f1}")
    if report.golden_accuracy < min_golden_accuracy:
        report.failures.append(f"Jeu de référence {report.golden_accuracy:.2%} < {min_golden_accuracy:.0%}")
    if report.invariance_rate < min_invariance:
        report.failures.append(f"Invariance {report.invariance_rate:.2%} < {min_invariance:.0%}")
    if not report.deterministic:
        report.failures.append("Prédictions non déterministes")
    return report


def check_with_params(model, test_df: pd.DataFrame, params: dict) -> QualityReport:
    q = params["quality"]
    return check(
        model,
        test_df,
        load_golden(q["golden_path"]),
        min_f1=params["evaluate"]["min_f1_macro"],
        min_golden_accuracy=q["min_golden_accuracy"],
        min_invariance=q["min_invariance_rate"],
    )
