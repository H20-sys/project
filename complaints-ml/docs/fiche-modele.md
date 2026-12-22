# Fiche modèle — `complaint-classifier`

| | |
|---|---|
| **Tâche** | Classer une réclamation de consommateur (texte libre en anglais) dans l'un des 7 produits financiers |
| **Modèle** | TF-IDF (unigrammes et bigrammes, 200 000 termes, `sublinear_tf`) + LinearSVC (C = 0,3, classes pondérées), probabilités calibrées par régression sigmoïde (validation croisée à 3 plis) |
| **Version** | Registre MLflow `complaint-classifier`, alias `champion` ; entraînée le 21 décembre 2026 |
| **Responsable** | A (données et modèle), avec B (MLOps) |
| **Reproduction** | `dvc pull && dvc repro` (graine 42, `params.yaml`) |

## Usage prévu

- **Prévu** : aider les agents du service client à router les réclamations vers la bonne équipe produit.
  L'agent voit la classe, la confiance et les 3 classes les plus probables, et peut corriger.
- **Hors périmètre** : décision automatique sans relecture humaine ; textes dans une autre langue que
  l'anglais ; détection de fraude ou évaluation de la gravité d'une réclamation.

## Données

- **Source** : base publique des réclamations du CFPB (domaine public), via un instantané figé des
  réclamations avec narratif ([ADR 001](adr/001-source-des-donnees.md)) ; réclamations reçues de 2015 au
  début de 2024.
- **Échantillon** : 100 000 réclamations tirées avec la graine 42 ; aucune classe ne dépasse 25 % du total.
- **Classes** : 20 intitulés de produits CFPB (anciens et actuels) regroupés en 7 classes ; 2 produits trop hétérogènes sont exclus (`params.yaml`, `classes`).
- **Nettoyage** : minuscules, accents retirés, URL, courriels, dates masquées et masques `XXXX` supprimés,
  montants remplacés par un jeton ; 13 textes trop courts et 5 597 doublons retirés, soit 94 390 réclamations.
- **Découpage stratifié** : 66 073 pour l'entraînement (70 %), 14 158 pour la validation (15 %) et 14 159 pour
  le test (15 %).

| Classe | Libellé | Entraînement | Test |
|---|---|---|---|
| `debt_collection` | Recouvrement de créances | 16 292 | 3 492 |
| `credit_reporting` | Rapport de crédit | 14 612 | 3 131 |
| `credit_card` | Carte de crédit ou prépayée | 9 863 | 2 114 |
| `mortgage` | Prêt immobilier | 8 154 | 1 747 |
| `bank_account` | Compte bancaire | 7 346 | 1 574 |
| `loan` | Prêt (étudiant, auto, personnel) | 7 054 | 1 511 |
| `money_transfer` | Transfert d'argent | 2 752 | 590 |

## Performances (jeu de test, jamais vu à l'entraînement ni pour le choix des hyperparamètres)

| Métrique | Valeur | Exigence |
|---|---|---|
| **F1 macro** | **0,830** | ≥ 0,75 (seuil fixé à J2) ; cible 0,82 : atteinte |
| F1 pondéré | 0,839 | |
| Exactitude | 0,840 | |
| F1 macro en validation croisée (entraînement) | 0,821 | |
| Latence d'une prédiction, p50 / p95 | 4,0 ms / 5,0 ms | API : p95 < 300 ms |
| Cas de référence (50 réclamations écrites à la main) | 50 / 50 | ≥ 80 % |
| Invariance (casse, espaces, ponctuation, URL, masques) | 100 % | 100 % |

| Classe | Précision | Rappel | F1 |
|---|---|---|---|
| Prêt immobilier | 0,916 | 0,934 | **0,925** |
| Recouvrement de créances | 0,843 | 0,851 | 0,847 |
| Rapport de crédit | 0,838 | 0,828 | 0,833 |
| Compte bancaire | 0,812 | 0,840 | 0,826 |
| Carte de crédit ou prépayée | 0,816 | 0,818 | 0,817 |
| Prêt | 0,816 | 0,817 | 0,817 |
| Transfert d'argent | 0,815 | 0,685 | **0,744** |

![Matrice de confusion](../reports/confusion_matrix.png)

## Erreurs principales

| Classe réelle | Prédite | Nombre (sur 14 159) | Explication |
|---|---|---|---|
| Rapport de crédit | Recouvrement | 270 | Une dette contestée apparaît dans le rapport de crédit : les deux produits sont légitimes |
| Recouvrement | Rapport de crédit | 265 | Même frontière, dans l'autre sens |
| Carte de crédit | Compte bancaire | 121 | Services de paiement (PayPal, cartes de débit) proches des comptes |
| Transfert d'argent | Compte bancaire | 118 | Virements entre comptes, applications de paiement |
| Prêt | Recouvrement | 113 | Prêt impayé transmis à un recouvreur |

La moitié des confusions les plus fréquentes oppose **rapport de crédit** et **recouvrement** : la
réclamation parle souvent des deux, et l'étiquette CFPB reflète le produit choisi par le consommateur, pas
un jugement d'expert. Le détail et des exemples sont dans `reports/errors.json`.

## Limites et risques

- **Transfert d'argent** : classe la plus rare (4 % des données) et la moins bien reconnue (rappel 0,68) ;
  près d'une réclamation sur trois part vers « compte bancaire ». À surveiller, à renforcer en données.
- **Dérive** : les données s'arrêtent début 2024 ; de nouveaux produits (paiement fractionné, crypto-actifs)
  ou de nouvelles formulations peuvent dégrader le modèle. Les corrections des agents (`/v1/feedback`) servent
  à mesurer cette dérive et à réentraîner.
- **Langue** : anglais uniquement ; un texte en français est classé, mais sans fiabilité.
- **Longueur** : l'API accepte 5 000 caractères ; 95 % des réclamations d'entraînement en font moins de 3 333.
- **Étiquettes bruitées** : la catégorie est choisie par le consommateur ; une partie des « erreurs » sont des
  réclamations qui relèvent réellement de deux produits.
- **Équité** : les narratifs sont anonymisés par le CFPB et le modèle n'utilise aucun attribut personnel ;
  aucune analyse par groupe de population n'est possible avec ces données.

## Alternatives évaluées

Douze configurations sont comparées dans MLflow (`python -m src.experiments`) : régression logistique,
LinearSVC et Complement Naive Bayes, sur unigrammes ou bigrammes, avec ou sans pondération des classes. Le
tableau est en annexe du rapport. Les Transformers (DistilBERT) sont optionnels et hors du chemin critique
(cahier des charges) : sans GPU, le gain attendu ne justifie pas le coût d'entraînement et de latence.
