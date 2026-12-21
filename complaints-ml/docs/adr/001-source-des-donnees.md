# ADR 001 — Source des données : instantané figé des réclamations CFPB

- **Statut** : accepté, 21 décembre 2026
- **Décideurs** : A (données), B (MLOps)

## Contexte

Le cahier des charges impose la base publique des réclamations du Consumer Financial Protection Bureau
(CFPB), avec le texte libre des consommateurs (*consumer complaint narrative*).

À l'acquisition (21 décembre 2026) :

- le CFPB **ne publie plus de narratifs** depuis août 2026 : l'export complet actuel ne contient plus la
  colonne de texte, seulement les champs structurés ;
- l'API de la base refuse les accès automatisés depuis notre environnement ;
- sans texte, le projet de classification n'a pas d'objet.

## Décision

Utiliser l'instantané public `BEE-spoke-data/consumer-finance-complaints`, configuration `has-text`,
hébergé sur Hugging Face : export CFPB d'origine, restreint aux réclamations avec narratif (1,69 million
de lignes, licence **CC0**, comme les données du CFPB).

Pour la reproductibilité :

- la **révision** du jeu est épinglée (`hf_revision` dans `params.yaml`) ;
- l'**empreinte SHA-256** de chacun des trois fichiers parquet est vérifiée au téléchargement : un fichier
  modifié ou corrompu arrête le pipeline ;
- l'échantillon tiré (100 000 réclamations, graine 42, plafond de 25 % par classe) est versionné par
  **DVC** (`data/raw/complaints.csv.dvc`) : l'équipe partage exactement les mêmes données.

Un générateur de **données synthétiques** (`python -m src.download --source synthetic`) reproduit le schéma
et sert aux tests automatisés et à la CI, qui ne téléchargent pas 1,5 Go.

## Conséquences

- Les données s'arrêtent à la date de l'instantané (début 2024) : le modèle ne voit pas les réclamations postérieures.
  C'est sans effet sur l'objectif pédagogique, et c'est documenté dans la fiche modèle.
- Les narratifs ont déjà été anonymisés par le CFPB (masques `XXXX`, montants `{$…}`) : aucune donnée
  personnelle supplémentaire n'est traitée.
- Si le CFPB republie les narratifs, il suffit d'ajouter une source dans `src/download.py`, sans changer
  les étapes suivantes du pipeline : elles ne dépendent que du schéma de `data/raw/complaints.csv`.

## Options écartées

| Option | Raison |
|---|---|
| API du CFPB | Accès automatisés refusés ; plus de narratifs publiés |
| Export CSV complet du CFPB | Plus de colonne de texte |
| Jeu `CFPB/consumer-finance-complaints` sur Hugging Face | Script de téléchargement seul, qui pointe vers l'export CFPB sans texte |
| Données uniquement synthétiques | Ne permettraient pas d'évaluer un vrai modèle |
