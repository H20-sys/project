"""Modèle factice à mots-clés : il sert le contrat d'API v0 avant que le vrai modèle existe.

Même interface que le pipeline scikit-learn (classes_, predict, predict_proba) :
l'interface peut être développée et testée sans attendre l'entraînement. Interdit en production.
"""

from __future__ import annotations

import numpy as np

from src.cleaning import clean_text
from src.labels import CLASSES

KEYWORDS = {
    "credit_reporting": ["credit report", "bureau", "equifax", "experian", "transunion", "inquiry", "score"],
    "debt_collection": ["collector", "collection", "debt", "validate", "garnish"],
    "credit_card": ["credit card", "card", "apr", "chargeback", "rewards", "annual fee"],
    "bank_account": ["checking", "savings", "overdraft", "deposit", "branch", "account"],
    "mortgage": ["mortgage", "escrow", "foreclosure", "servicer", "refinance", "home loan"],
    "loan": ["student loan", "auto loan", "car", "payday", "lease", "personal loan", "forgiveness"],
    "money_transfer": ["transfer", "wire", "zelle", "paypal", "crypto", "bitcoin", "remittance", "cash app"],
}


class DummyKeywordModel:
    classes_ = np.array(CLASSES)

    def predict_proba(self, texts) -> np.ndarray:
        rows = []
        for text in texts:
            clean = clean_text(text)
            scores = np.array([sum(clean.count(k) for k in KEYWORDS[c]) for c in CLASSES], dtype=float)
            exp = np.exp(scores - scores.max())
            rows.append(exp / exp.sum())
        return np.vstack(rows)

    def predict(self, texts) -> np.ndarray:
        return self.classes_[np.argmax(self.predict_proba(texts), axis=1)]
