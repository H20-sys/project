"""Classes du modèle et libellés français affichés par l'API et l'interface.

Source unique : params.yaml associe les produits CFPB à ces identifiants,
un test vérifie que les deux restent cohérents.
"""

CLASS_LABELS_FR: dict[str, str] = {
    "credit_reporting": "Rapport de crédit",
    "debt_collection": "Recouvrement de dettes",
    "credit_card": "Carte de crédit ou prépayée",
    "bank_account": "Compte bancaire",
    "mortgage": "Prêt immobilier",
    "loan": "Prêt à la consommation (étudiant, auto, personnel)",
    "money_transfer": "Transfert d'argent et monnaie virtuelle",
}

CLASSES: list[str] = sorted(CLASS_LABELS_FR)


def label_fr(label: str) -> str:
    """Libellé français d'une classe ; l'identifiant lui-même si la classe est inconnue."""
    return CLASS_LABELS_FR.get(label, label)
