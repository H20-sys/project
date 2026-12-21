# Guide utilisateur — classer les réclamations clients

Ce guide s'adresse aux agents du service client. Aucune connaissance technique n'est nécessaire.

## Ce que fait l'application

Vous collez le texte d'une réclamation (en anglais, comme dans la base du CFPB) et l'application indique le
**produit concerné**, parmi 7 catégories, avec un **niveau de confiance**. Vous pouvez aussi classer un
fichier CSV entier.

| Catégorie | Exemples de réclamations |
|---|---|
| Rapport de crédit | Erreur dans un rapport de solvabilité, litige non traité par une agence |
| Recouvrement de créances | Appels répétés d'un recouvreur, dette déjà payée ou inconnue |
| Carte de crédit ou prépayée | Double débit, frais contestés, fraude sur la carte |
| Compte bancaire | Compte bloqué, frais de découvert, dépôt non crédité |
| Prêt immobilier | Dossier de modification perdu, saisie, compte séquestre |
| Prêt (étudiant, auto, personnel) | Échéancier de prêt étudiant, reprise de véhicule |
| Transfert d'argent | Virement non reçu, monnaie virtuelle, service de transfert |

## Se connecter

1. Ouvrez l'adresse communiquée par l'équipe (par exemple `https://complaints.exemple.fr`).
2. Saisissez votre **identifiant** et votre **mot de passe**, puis cliquez sur **Se connecter**.
3. La session dure **30 minutes**. Ensuite, l'application vous ramène à l'écran de connexion avec le message
   « Session expirée ou identifiants incorrects » : reconnectez-vous.

Après 10 tentatives de connexion manquées en une minute, l'accès est bloqué une minute.

## Classer une réclamation

1. Dans le menu de gauche, choisissez **Classer une réclamation**.
2. Collez le texte dans la zone **Texte de la réclamation** (de 10 à 5 000 caractères).
3. Cliquez sur **Classer**.

Le résultat affiche :

- la **classe prédite** et sa **confiance** (par exemple 91 %) ;
- les **3 classes les plus probables**, avec leurs probabilités.

**Comment lire la confiance ?** Au-dessus de 70 %, la prédiction est généralement fiable. En dessous de
50 %, la réclamation touche souvent plusieurs produits (par exemple une carte de crédit *et* un rapport de
crédit) : vérifiez les deux premières classes avant de router la réclamation.

### Signaler une erreur

Si la classe prédite est fausse, choisissez la **Bonne classe** sous le résultat, puis cliquez sur
**Signaler une mauvaise classe**. La correction est conservée 90 jours et servira au prochain entraînement
du modèle.

## Classer un fichier CSV

1. Choisissez **Import CSV**.
2. Déposez un fichier `.csv` (séparateur virgule ou point-virgule, encodage UTF-8 de préférence). Seules
   les **5 000 premières lignes** sont classées.
3. Choisissez la **colonne contenant le texte**.
4. Cliquez sur **Classer le fichier** : une barre de progression s'affiche (les textes partent par lots de 100).
5. Le tableau de résultats ajoute trois colonnes : `classe`, `classe_fr` et `confiance`. Un graphique montre
   la répartition des classes.
6. Cliquez sur **Exporter en CSV** pour télécharger `reclamations_classees.csv`.

Les lignes trop courtes ou trop longues ne sont pas envoyées : elles apparaissent avec la mention
« texte invalide (10 à 5 000 caractères) ».

## Consulter le modèle

La page **Modèle** affiche la version du modèle en service, sa date d'entraînement, ses performances
mesurées sur des réclamations jamais vues à l'entraînement (F1 macro, exactitude) et la liste des classes.

## Messages d'erreur

| Message | Que faire |
|---|---|
| Session expirée ou identifiants incorrects : reconnectez-vous. | Votre session de 30 minutes a expiré, ou la saisie est fausse : reconnectez-vous ; en cas d'oubli, demandez un nouveau mot de passe à l'administrateur |
| Accès refusé : votre rôle ne permet pas cette opération. | Cette action demande le rôle administrateur |
| Texte invalide : une réclamation doit contenir entre 10 et 5 000 caractères. | Raccourcissez ou complétez le texte |
| Requête trop volumineuse (1 Mo maximum) | Réduisez la taille des textes du fichier |
| Trop de requêtes : réessayez dans N secondes. | Plus de 60 classements en une minute : patientez le temps indiqué |
| Le modèle n'est pas encore chargé : réessayez dans quelques instants. | Le modèle démarre : réessayez dans une minute |
| API indisponible : le service de classification ne répond pas. | Réessayez plus tard, puis prévenez l'équipe si le problème persiste |

## Bonnes pratiques

- Ne collez **pas de données personnelles** (nom, numéro de compte, adresse) : remplacez-les par `XXXX`,
  comme le fait le CFPB.
- Le modèle aide au tri ; la décision finale reste celle de l'agent.
- Déconnectez-vous (**Se déconnecter**, en bas du menu) sur un poste partagé.
