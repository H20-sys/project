# 2. Données et analyse exploratoire

## 2.1 Source et acquisition

Le cahier des charges impose la base des réclamations du CFPB. À l'acquisition (21 décembre 2026), deux
obstacles sont apparus : le CFPB ne publie plus les narratifs depuis août 2026, et son API refuse les accès
automatisés. L'équipe utilise donc un **instantané public figé** de la base, restreint aux réclamations avec
narratif (1,69 million de lignes, licence CC0), hébergé sur Hugging Face
([ADR 001](../adr/001-source-des-donnees.md)).

La reproductibilité repose sur trois mécanismes :

- la **révision** du jeu de données est épinglée dans `params.yaml` ;
- l'**empreinte SHA-256** des trois fichiers source est vérifiée : un fichier modifié arrête le pipeline ;
- l'échantillon de travail est versionné par **DVC** : toute l'équipe utilise exactement les mêmes lignes.

**Échantillonnage.** 100 000 réclamations sont tirées avec la graine 42. Pour limiter le déséquilibre, aucune
classe ne peut dépasser 25 % de l'échantillon : les quotas sont répartis proportionnellement aux effectifs
disponibles, avec un plafond (algorithme de remplissage itératif, `src/download.py`). Sans plafond, le
rapport de crédit représenterait 57 % des données.

## 2.2 Schéma et validation

Chaque étape valide ses données avec **pandera** ; une règle violée arrête le pipeline (tests au chapitre 7).

| Colonne | Type | Règles |
|---|---|---|
| `complaint_id` | entier | unique, positif |
| `date_received` | date | |
| `product` | texte | intitulé CFPB |
| `text` | texte | 10 à 20 000 caractères après ingestion |
| `label` | texte | une des 7 classes |

## 2.3 Des produits aux classes

Le CFPB a renommé ses catégories plusieurs fois (par exemple *Credit reporting* devient *Credit reporting,
credit repair services, or other personal consumer reports* en 2017). Les 20 intitulés rencontrés sont
regroupés en **7 classes** ; deux produits trop hétérogènes et rares (*Debt or credit management*,
*Other financial service*) sont exclus. La table de correspondance est dans `params.yaml`.

![Répartition des classes dans l'échantillon](figures/classes.png)

| Classe | Réclamations | Part |
|---|---|---|
| Rapport de crédit | 25 000 | 25,0 % (plafond) |
| Recouvrement de créances | 24 053 | 24,1 % |
| Carte de crédit ou prépayée | 14 713 | 14,7 % |
| Prêt immobilier | 11 661 | 11,7 % |
| Compte bancaire | 10 498 | 10,5 % |
| Prêt (étudiant, auto, personnel) | 10 124 | 10,1 % |
| Transfert d'argent | 3 951 | 4,0 % |

Le déséquilibre reste marqué : la plus grande classe est 6 fois plus fréquente que la plus petite. Le F1
**macro**, qui donne le même poids à chaque classe, est donc la métrique principale, et les classes sont
pondérées à l'entraînement.

## 2.4 Analyse exploratoire

![Longueur des réclamations](figures/longueur_textes.png)

| Indicateur | Valeur |
|---|---|
| Longueur médiane | 752 caractères (137 mots) |
| 5 % / 95 % des longueurs | 139 / 3 333 caractères |
| Texte le plus long | 32 722 caractères |
| Réclamations contenant des masques `XXXX` | 79,9 % |
| Doublons après nettoyage | 5 604 (5,6 %) |
| Période couverte | 2015 au début de 2024 (la moitié après 2021) |

Observations utiles à la modélisation :

- **Anonymisation** : 80 % des textes contiennent des masques `XXXX` (noms, dates, numéros) et des montants
  `{$1,200.00}`. Ces masques n'apportent pas d'information sur le produit : ils sont retirés.
- **Doublons** : des consommateurs déposent la même réclamation auprès de plusieurs entreprises. Gardés, ils
  fuiraient entre entraînement et test et gonfleraient les scores : ils sont supprimés avant le découpage.
- **Vocabulaire discriminant** : chaque produit a ses mots et ses marques (*escrow*, *foreclosure* pour le
  prêt immobilier ; *Equifax*, *Experian*, *TransUnion* pour le rapport de crédit ; *Navient*, *Nelnet* pour
  les prêts étudiants ; *Coinbase*, *PayPal*, *Venmo* pour les transferts ; voir le tableau 3.4). Un modèle à
  base de mots et de bigrammes est donc un bon point de départ.

**À compléter (A)** : mots les plus fréquents par classe, évolution par année.

## 2.5 Nettoyage et découpage

Le nettoyage (`src/cleaning.py`) est **idempotent** (l'appliquer deux fois ne change rien) et intégré au
modèle : l'API applique exactement le même traitement qu'à l'entraînement.

1. suppression des apostrophes (*don't* devient *dont*), puis passage en ASCII et en minuscules ;
2. suppression des URL, adresses électroniques, dates masquées et masques `XXXX` ;
3. remplacement des montants par le jeton `amount` ;
4. suppression de la ponctuation et des espaces multiples.

| Étape | Lignes |
|---|---|
| Échantillon brut | 100 000 |
| Textes trop courts après nettoyage (moins de 10 caractères) | − 13 |
| Doublons | − 5 597 |
| **Jeu propre** | **94 390** |

Le jeu propre est découpé de façon **stratifiée** (graine 42) : 66 073 réclamations pour l'entraînement
(70 %), 14 159 pour la validation (15 %) et 14 159 pour le test (15 %). Le jeu de test n'est utilisé qu'une
fois, pour l'évaluation finale.
