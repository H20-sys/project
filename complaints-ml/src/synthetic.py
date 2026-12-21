"""Réclamations synthétiques au format brut, pour la CI et les tests hors ligne.

Elles ne servent jamais à mesurer la performance du modèle : seulement à vérifier
que la chaîne fonctionne sans télécharger les vraies données.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Un produit CFPB représentatif par classe, pour passer par le même regroupement.
PRODUCTS = {
    "credit_reporting": "Credit reporting or other personal consumer reports",
    "debt_collection": "Debt collection",
    "credit_card": "Credit card or prepaid card",
    "bank_account": "Checking or savings account",
    "mortgage": "Mortgage",
    "loan": "Vehicle loan or lease",
    "money_transfer": "Money transfer, virtual currency, or money service",
}

SUBJECTS = {
    "credit_reporting": [
        "my credit report",
        "the credit bureau",
        "Equifax",
        "Experian",
        "TransUnion",
        "my credit score",
        "a hard inquiry on my file",
        "the consumer reporting agency",
    ],
    "debt_collection": [
        "a debt collector",
        "the collection agency",
        "a collection account",
        "this alleged debt",
        "the debt buyer",
        "a collector calling my workplace",
        "the collection letter",
        "a medical debt in collections",
    ],
    "credit_card": [
        "my credit card",
        "the card issuer",
        "my prepaid card",
        "the annual fee on my card",
        "the credit limit",
        "a charge on my card statement",
        "my card rewards points",
        "the card balance transfer",
    ],
    "bank_account": [
        "my checking account",
        "my savings account",
        "the bank branch",
        "an overdraft fee",
        "a deposit to my account",
        "the debit card linked to my checking",
        "my account was frozen by the bank",
        "the bank teller",
    ],
    "mortgage": [
        "my mortgage",
        "the mortgage servicer",
        "the escrow account",
        "my home loan modification",
        "the foreclosure notice",
        "the refinance of my house",
        "my monthly mortgage payment",
        "the property tax escrow",
    ],
    "loan": [
        "my student loan",
        "the auto loan",
        "my car loan lender",
        "the personal loan",
        "a payday loan",
        "the vehicle lease",
        "my loan servicer for student debt",
        "the title loan on my car",
    ],
    "money_transfer": [
        "a wire transfer",
        "the money transfer app",
        "my PayPal transfer",
        "a Western Union payment",
        "the crypto exchange",
        "my bitcoin wallet",
        "an international remittance",
        "a Zelle payment sent to a scammer",
    ],
}

ISSUES = {
    "credit_reporting": [
        "shows an account that is not mine",
        "reports incorrect late payments",
        "did not complete the dispute investigation",
        "contains identity theft accounts",
        "lists inaccurate personal information",
    ],
    "debt_collection": [
        "keeps calling me about a debt I do not owe",
        "refused to validate the debt",
        "threatened to sue me and garnish my wages",
        "is collecting on a debt that was already paid",
        "sent harassing messages to my family",
    ],
    "credit_card": [
        "charged an unauthorized purchase",
        "raised my interest rate without notice",
        "refused my chargeback dispute",
        "closed my card account and kept the rewards",
        "applied a late fee even though I paid on time",
    ],
    "bank_account": [
        "charged repeated overdraft fees",
        "put a hold on my deposit for weeks",
        "closed my account without explanation",
        "refused to reverse a fraudulent withdrawal",
        "did not honor the promised bonus for opening the account",
    ],
    "mortgage": [
        "misapplied my payments to escrow",
        "denied my loan modification application",
        "started foreclosure while I was in forbearance",
        "increased my escrow shortage without explanation",
        "lost the paperwork for my refinance closing",
    ],
    "loan": [
        "reported the wrong balance on my student loan",
        "repossessed my car without notice",
        "charged hidden fees on the loan",
        "refused income driven repayment or forgiveness",
        "added interest that was never disclosed in the loan agreement",
    ],
    "money_transfer": [
        "never delivered the funds to the recipient",
        "froze my transfer and will not refund it",
        "allowed a scam payment and refused to help",
        "charged an exchange rate fee that was not disclosed",
        "locked my wallet and I cannot withdraw my coins",
    ],
}

FILLERS = [
    "I contacted them several times.",
    "Nobody answered my emails.",
    "This has been going on for months.",
    "I have documents proving it.",
    "Please help me resolve this problem.",
    "I was told someone would call me back.",
    "Customer service was rude.",
    "I am very frustrated with the company.",
    "On XX/XX/2023 I called again about {$450.00}.",
    "The representative XXXX could not explain anything.",
]


def generate(n: int = 6000, seed: int = 42, noise: float = 0.08) -> pd.DataFrame:
    """Jeu brut synthétique (mêmes colonnes que data/raw/complaints.csv).

    `noise` : part de textes qui mélangent le vocabulaire d'une autre classe,
    pour que le problème ne soit pas trivialement séparable.
    """
    rng = np.random.default_rng(seed)
    classes = list(PRODUCTS)
    rows = []
    for i in range(n):
        label = classes[i % len(classes)]
        subject = rng.choice(SUBJECTS[label])
        issue = rng.choice(ISSUES[label])
        parts = [f"I am writing about {subject} because it {issue}."]
        if rng.random() < noise:
            other = rng.choice([c for c in classes if c != label])
            parts.append(f"I also mentioned {rng.choice(SUBJECTS[other])}.")
        parts += list(rng.choice(FILLERS, size=rng.integers(1, 4), replace=False))
        rng.shuffle(parts[1:])
        rows.append(
            {
                "complaint_id": 1_000_000 + i,
                "date_received": f"2025-{1 + i % 12:02d}-{1 + i % 28:02d}",
                "product": PRODUCTS[label],
                "text": " ".join(parts),
            }
        )
    return pd.DataFrame(rows)
