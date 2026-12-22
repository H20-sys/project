
# ADR 009 — Choix du seuil d'alerte économique

**Date :** 22 décembre 2026  
**Statut :** Accepté  
**Projet :** MaintAI — TP10  
**Version :** 1.0.0

## Contexte

MaintAI utilise un modèle de régression logistique pour prédire les pannes d'équipements industriels.

Le seuil initial de classification était fixé à 0,30. Cependant, dans le contexte de la maintenance industrielle, une panne non détectée peut entraîner un coût supérieur à celui d'une fausse alerte.

## Décision

Nous retenons un seuil de classification de **0,15**, sur la base de l'évaluation économique réalisée pendant le Sprint 1.

Les coûts retenus sont :

- Panne non détectée : 10 000 DH.
- Fausse alerte : 1 500 DH.

## Résultats

| Indicateur | Seuil 0,30 | Seuil 0,15 |
|---|---:|---:|
| Vrais positifs | 102 | 119 |
| Faux positifs | 62 | 119 |
| Faux négatifs | 34 | 17 |
| Vrais négatifs | 802 | 745 |
| Rappel | 75,0 % | 87,5 % |
| Précision | 62,2 % | 50,0 % |
| Coût total estimé | 433 000 DH | 348 500 DH |

Le seuil retenu réduit le coût estimé de **84 500 DH**, soit environ **19,5 %**.

## Conséquences

Le nouveau seuil améliore la détection des pannes, mais augmente le nombre de fausses alertes.

Ce compromis est accepté dans le cadre des hypothèses économiques du TP10.

## Limites

Les résultats proviennent de données synthétiques. Les coûts et le seuil devront être réévalués avec des données industrielles réelles avant tout déploiement opérationnel.
