# 10. Conclusion et perspectives

## 10.1 Bilan

Le projet livre un service complet de classification de réclamations, de la donnée brute à l'interface :

- un modèle TF-IDF + LinearSVC calibré qui atteint un **F1 macro de 0,830** sur 14 159 réclamations jamais
  vues, au-dessus de la cible de 0,82, avec une prédiction en 5 ms au plus (p95) ;
- une API sécurisée (JWT, rôles, limitation de débit, OWASP API Top 10) et une interface utilisable sans
  connaissance technique ;
- une chaîne MLOps où chaque modèle en production est relié au code, aux données et aux paramètres qui l'ont
  produit, et ne remplace le précédent qu'après une porte de qualité ;
- une stack Docker déployable par une personne extérieure, avec retour arrière en moins d'une minute pour le
  modèle.

La principale limite est la classe **transfert d'argent** (F1 0,74), la plus rare, souvent confondue avec
les comptes bancaires. Une part des erreurs restantes n'en est pas vraiment : beaucoup de réclamations
relèvent de deux produits (une dette contestée qui apparaît dans le rapport de crédit), et l'étiquette est
celle choisie par le consommateur.

## 10.2 Perspectives

**Dérive des données.** Les données s'arrêtent début 2024, et les produits financiers évoluent (paiement
fractionné, crypto-actifs). Les corrections des agents (`/v1/feedback`) permettent de mesurer la précision
réelle en production. L'étape suivante est un tableau de suivi : répartition des classes prédites, confiance
moyenne et taux de correction par semaine, avec une alerte quand ils s'écartent de la référence.

**Réentraînement automatique.** Le pipeline DVC et la porte de qualité permettent déjà un réentraînement sans
risque : un modèle moins bon n'est jamais promu. Il reste à planifier le job `train` (par exemple chaque mois,
ou sur alerte de dérive) en intégrant les corrections validées aux données d'entraînement.

**Multilingue.** Le modèle ne traite que l'anglais. Pour des réclamations en français ou en arabe, deux pistes :
un modèle multilingue de type Transformer (DistilBERT multilingue, XLM-R), ou une traduction automatique en
amont, plus simple mais qui ajoute de la latence.

**Modèles plus riches.** Un Transformer affiné gagnerait probablement quelques points de F1, au prix d'un GPU
pour l'entraînement et d'une latence plus élevée. Le registre et la porte de qualité permettent de l'évaluer
comme challenger, sans changer l'API.

**Multi-étiquettes.** Puisque certaines réclamations concernent deux produits, l'interface pourrait proposer
les deux premières classes quand la confiance est faible, plutôt qu'une seule.

**À compléter (A)** : ce que l'équipe retient du projet.
