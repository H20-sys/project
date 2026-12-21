# 1. Introduction, contexte et objectifs

## 1.1 Contexte

Les établissements financiers reçoivent chaque jour des milliers de réclamations écrites. Avant d'être
traitée, chaque réclamation doit être lue puis transmise à l'équipe du produit concerné : cartes, crédits
immobiliers, recouvrement, comptes… Ce tri manuel est lent, coûteux et inégal d'un agent à l'autre.

Aux États-Unis, le Consumer Financial Protection Bureau (CFPB) publie les réclamations reçues, avec la
catégorie de produit choisie par le consommateur et, depuis 2015, le texte libre de la réclamation
lorsque le consommateur l'accepte. Ces données publiques, anonymisées et volumineuses, se prêtent à
l'apprentissage d'un classifieur de textes.

## 1.2 Objectifs

Le projet livre un **service complet de classification automatique**, utilisable par des agents non
techniciens et exploitable en production :

1. un **modèle** qui prédit la catégorie de produit d'une réclamation, avec un F1 macro supérieur au seuil
   fixé au jalon J2 (0,75 ; cible 0,82) ;
2. une **API REST sécurisée** (authentification, rôles, limitation de débit) documentée par OpenAPI ;
3. une **interface web** pour classer une réclamation ou un fichier CSV ;
4. une chaîne **MLOps** reproductible : données et pipeline versionnés (DVC), expériences et modèles suivis
   (MLflow), intégration continue (GitHub Actions) ;
5. un **déploiement** conteneurisé derrière un reverse proxy HTTPS, documenté pour une personne extérieure.

## 1.3 Périmètre et contraintes

- **Langue** : réclamations en anglais (langue des données CFPB) ; interface et documentation en français.
- **Classes** : 7 catégories, obtenues en regroupant les intitulés de produits du CFPB (chapitre 2).
- **Équipe et délai** : le cahier des charges prévoit 4 personnes sur 8 semaines. L'équipe compte
  **5 membres** et livre le **28 décembre 2026**, soit une semaine : le rôle « interface et déploiement » a été
  séparé en deux, et le planning resserré en 5 jalons (chapitre 9).
- **Moyens** : pas de GPU ; le modèle de référence TF-IDF est donc privilégié, les Transformers restant
  optionnels.

## 1.4 Résultats en bref

| Objectif | Résultat |
|---|---|
| F1 macro en test (cible 0,82) | **0,830** |
| Latence d'une prédiction (p95) | 5,0 ms pour le modèle ; p95 de l'API sous charge : **À compléter** (Locust) |
| Tests automatisés | 159 tests réussis (+ 4 sur la stack déployée), couverture 98 % |
| Reproductibilité | `dvc repro` : mêmes métriques sur une autre machine (**À compléter** : preuve) |

## 1.5 Organisation du document

Le chapitre 2 décrit les données et leur préparation, le chapitre 3 les modèles comparés et l'analyse des
erreurs. Les chapitres 4 à 6 présentent l'architecture, l'API et sa sécurité, puis la chaîne MLOps. Le
chapitre 7 rassemble les résultats des tests, le chapitre 8 le déploiement et le chapitre 9 la gestion du
projet. Le chapitre 10 conclut et ouvre des perspectives.
