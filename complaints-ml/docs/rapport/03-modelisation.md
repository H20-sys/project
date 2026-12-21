# 3. Modélisation, résultats et analyse des erreurs

## 3.1 Démarche

1. **Représentation** : TF-IDF sur les textes nettoyés, unigrammes seuls ou unigrammes et bigrammes,
   200 000 termes au plus, termes présents dans au moins 3 réclamations et dans au plus 90 % d'entre elles,
   fréquences amorties (`sublinear_tf`).
2. **Classifieurs linéaires**, adaptés aux grands vocabulaires creux et rapides sans GPU : régression
   logistique (modèle de référence imposé), LinearSVC et Complement Naive Bayes.
3. **Sélection** sur le jeu de validation (12 configurations, tableau 3.2), puis réglage de l'hyperparamètre
   retenu par validation croisée à 3 plis sur l'entraînement.
4. **Évaluation finale**, une seule fois, sur le jeu de test.

La métrique principale est le **F1 macro**, moyenne non pondérée des F1 par classe : avec des classes
déséquilibrées (4 % à 25 %), l'exactitude masquerait une classe rare mal reconnue.

## 3.2 Comparaison des modèles

Toutes les configurations sont entraînées sur les mêmes 66 073 réclamations et évaluées sur les mêmes
14 159 réclamations de validation ; chacune est un run MLflow (`python -m src.experiments`).

| Rang | Représentation | Modèle | Hyperparamètre | F1 macro (val.) | Exactitude | Entraînement | Latence p95 |
|---|---|---|---|---|---|---|---|
| 1 | Bigrammes | **LinearSVC** | C = 0,3 | **0,8286** | 0,8405 | 15 s | 4,9 ms |
| 2 | Bigrammes | LinearSVC sans pondération | C = 0,3 | 0,8285 | 0,8407 | 14 s | 5,0 ms |
| 3 | Bigrammes | LinearSVC | C = 1 | 0,8278 | 0,8412 | 24 s | 5,7 ms |
| 4 | Bigrammes | Régression logistique | C = 3 | 0,8246 | 0,8378 | 72 s | 2,1 ms |
| 5 | Bigrammes | Régression logistique | C = 10 | 0,8243 | 0,8385 | 106 s | 2,0 ms |
| 6 | Unigrammes | LinearSVC | C = 0,3 | 0,8230 | 0,8348 | 20 s | 4,4 ms |
| 7 | Bigrammes | LinearSVC | C = 0,1 | 0,8214 | 0,8335 | 12 s | 5,0 ms |
| 8 | Bigrammes | Régression logistique | C = 1 | 0,8191 | 0,8323 | 63 s | 2,1 ms |
| 9 | Unigrammes | Régression logistique | C = 3 | 0,8119 | 0,8262 | 12 s | 1,4 ms |
| 10 | Bigrammes | Complement NB | α = 0,1 | 0,7904 | 0,8127 | 0,4 s | 6,5 ms |
| 11 | Bigrammes | Complement NB | α = 0,3 | 0,7889 | 0,8125 | 0,4 s | 6,3 ms |
| 12 | Unigrammes | Complement NB | α = 0,3 | 0,7730 | 0,7959 | 0,1 s | 2,2 ms |

*Tableau 3.2 — Les durées d'entraînement excluent la vectorisation (34 s en bigrammes, 16 s en unigrammes).
La latence est mesurée pour une réclamation, nettoyage compris. Le LinearSVC est calibré (3 plis), ce qui
multiplie son temps d'entraînement et sa latence.*

Enseignements :

- les **bigrammes** apportent environ un point de F1 pour chaque famille de modèles (*credit report*,
  *debt collector*, *checking account* sont plus discriminants que leurs mots isolés) ;
- le **LinearSVC** dépasse la régression logistique de référence d'un demi-point et s'entraîne 5 fois plus
  vite ; il est retenu ;
- la **pondération des classes** change à peine le résultat : rappel de la classe rare (transfert d'argent)
  de 0,675 contre 0,669 sans pondération, F1 macro identique. La calibration des probabilités compense en
  grande partie le déséquilibre ; la pondération est conservée, sans effet négatif mesuré ;
- **Naive Bayes** est extrêmement rapide mais perd 4 points.

## 3.3 Modèle retenu

TF-IDF (unigrammes et bigrammes) et LinearSVC à classes pondérées, C = 0,3, choisi par validation croisée à
3 plis (F1 macro 0,821) dans la grille {0,1 ; 0,3 ; 1}. Le LinearSVC ne produit pas de probabilités : il est
**calibré** par régression sigmoïde (validation croisée à 3 plis), pour que la confiance affichée aux agents
ait un sens. Le nettoyage du texte fait partie du modèle.

| Jeu | F1 macro | Exactitude |
|---|---|---|
| Validation croisée (entraînement) | 0,821 | |
| Validation | 0,829 | 0,841 |
| **Test** | **0,830** | **0,840** |

Les scores de validation et de test sont très proches : le modèle ne s'est pas sur-ajusté au jeu de
validation utilisé pour la sélection.

| Classe | Précision | Rappel | F1 | Réclamations (test) |
|---|---|---|---|---|
| Prêt immobilier | 0,916 | 0,934 | 0,925 | 1 747 |
| Recouvrement de créances | 0,843 | 0,851 | 0,847 | 3 492 |
| Rapport de crédit | 0,838 | 0,828 | 0,833 | 3 131 |
| Compte bancaire | 0,812 | 0,840 | 0,826 | 1 574 |
| Carte de crédit ou prépayée | 0,816 | 0,818 | 0,817 | 2 114 |
| Prêt (étudiant, auto, personnel) | 0,816 | 0,817 | 0,817 | 1 511 |
| Transfert d'argent | 0,815 | 0,685 | 0,744 | 590 |

![Matrice de confusion sur le jeu de test](../../reports/confusion_matrix.png)

## 3.4 Ce que le modèle a appris

Termes de plus fort poids par classe (coefficients du LinearSVC, moyennés sur les 3 plis de calibration) :

| Classe | Termes les plus discriminants |
|---|---|
| Compte bancaire | bank, checking, banking, overdraft, branch, debit card, checking account, chime, savings, deposit |
| Carte de crédit | card, credit card, synchrony, discover, amex, the card, cards, citi, rewards, american express |
| Rapport de crédit | equifax, experian, transunion, inquiries, report, reporting, my report, accounts, inquiry |
| Recouvrement | debt, collection, collections, recovery, owe, collect, medical, calls, owed |
| Prêt | loan, navient, loans, vehicle, nelnet, car, finance, lease, payments, fedloan |
| Transfert d'argent | coinbase, paypal, transfer, venmo, money, wire, moneygram, transaction, scam, cashapp |
| Prêt immobilier | mortgage, escrow, modification, home, foreclosure, my mortgage, refinance, property, appraisal |

Les termes sont cohérents avec le métier : produits (*overdraft*, *escrow*), acteurs (agences de notation,
gestionnaires de prêts étudiants, plateformes de paiement) et situations (*foreclosure*, *scam*). Le modèle
s'appuie beaucoup sur les **noms d'entreprises** : c'est efficace, mais fragile si un nouvel acteur apparaît
(chapitre 10).

## 3.5 Analyse des erreurs

| Classe réelle | Classe prédite | Erreurs | Lecture |
|---|---|---|---|
| Rapport de crédit | Recouvrement | 270 | Dette contestée visible dans le rapport de crédit |
| Recouvrement | Rapport de crédit | 265 | Même frontière, dans l'autre sens |
| Carte de crédit | Compte bancaire | 121 | PayPal, cartes de débit, comptes en ligne |
| Transfert d'argent | Compte bancaire | 118 | Virements entre comptes, applications de paiement |
| Prêt | Recouvrement | 113 | Prêt impayé transmis à un recouvreur |
| Compte bancaire | Carte de crédit | 109 | |
| Rapport de crédit | Carte de crédit | 107 | Retard de paiement de carte signalé aux agences |

*Exemples réels dans `reports/errors.json`.*

La frontière **rapport de crédit / recouvrement** concentre à elle seule 535 erreurs, soit près d'un quart
du total. La lecture des exemples montre que beaucoup de ces réclamations relèvent **réellement des deux
produits** : *« je conteste une dette que je ne dois pas, et Experian refuse de la retirer de mon rapport »*.
L'étiquette est celle choisie par le consommateur ; aucun modèle ne peut la deviner à coup sûr. C'est
pourquoi l'interface affiche les trois classes les plus probables.

La classe **transfert d'argent** a le plus faible rappel (0,68) : c'est la plus rare (2 752 exemples
d'entraînement), et son vocabulaire (*transfer*, *account*, *bank*) recouvre celui des comptes bancaires.
Pistes : plus de données pour cette classe, ou un seuil de décision propre à la classe.

## 3.6 Tests comportementaux

| Test | Résultat |
|---|---|
| 50 cas de référence écrits à la main | 50 / 50 |
| Invariance (10 variantes par cas : casse, espaces, ponctuation, URL, masques, apostrophes) | 100 % |
| Déterminisme | Oui |

**À compléter (A)** : DistilBERT (optionnel) — si testé sur Colab, F1 obtenu et coût (temps
d'entraînement, latence), comparé au tableau 3.2.
