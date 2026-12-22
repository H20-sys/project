
# Fiche du modèle : MaintAI, prédiction de panne

**Version : 1.0.0** · **Date : 22 décembre 2026** · **Équipe : Groupe G2** Hiba chefchaouni moussaoui

## Ce que fait le modèle

MaintAI est un système de maintenance prédictive permettant d'estimer la probabilité de défaillance d'un équipement industriel à partir de relevés de capteurs.

Le modèle repose sur une **régression logistique**, précédée d'une standardisation des variables. Il produit une probabilité de panne comprise entre 0 et 1, ensuite comparée à un seuil d'alerte.

La décision finale d'intervention appartient au technicien de maintenance.

## Données

Les données utilisées sont synthétiques et générées par le module `maintai.dataset`.

Le jeu de données comprend **5 000 relevés**, dont environ **13,6 % correspondent à des pannes**.

Les quatre variables explicatives sont :

| Variable | Description | Unité |
|---|---|---|
| `temperature_c` | Température de fonctionnement | °C |
| `vibration_mm_s` | Intensité des vibrations | mm/s |
| `load_pct` | Charge de fonctionnement | % |
| `runtime_hours` | Durée cumulée d'utilisation | heures |

La cible représente l'occurrence ou l'absence d'une panne.

Les données sont divisées en 80 % pour l'entraînement et 20 % pour les tests, soit 4 000 et 1 000 observations.

## Performances

Les résultats obtenus sur le jeu de test avec le seuil 0,15 sont :

| Indicateur | Valeur |
|---|---:|
| Exactitude (accuracy) | 86,4 % |
| Rappel (recall) | 87,5 % |
| Précision | 50,0 % |
| F1-score | 63,6 % |

La stratégie naïve consistant à ne jamais prédire de panne atteint environ 86,4 % d'exactitude sur ce jeu de test, mais son rappel est nul.

Cela illustre pourquoi l'exactitude seule ne suffit pas à évaluer un système de maintenance prédictive.

## Seuil d'alerte

**Seuil utilisé : 0,15**

Le seuil a été choisi à partir d'une analyse économique des erreurs de classification, documentée dans l'ADR 009.

Hypothèses économiques :

- Coût d'une panne non détectée : 10 000 DH.
- Coût d'une fausse alerte : 1 500 DH.

Sur le jeu de test :

| Seuil | Faux positifs | Faux négatifs | Coût total |
|---|---:|---:|---:|
| 0,30 | 62 | 34 | 433 000 DH |
| 0,15 | 119 | 17 | 348 500 DH |

Le seuil 0,15 permet une réduction du coût estimé de **84 500 DH**, soit environ **19,5 %**, par rapport au seuil initial 0,30.

Cette comparaison dépend des coûts supposés et de la représentativité des données synthétiques.

## Ce qui compte pour le modèle

L'explicabilité repose sur les coefficients de la régression logistique et sur l'importance par permutation.

Les quatre variables sont prises en compte, avec une influence particulièrement importante des vibrations dans les tests réalisés.

L'endpoint `POST /v1/explain` fournit une explication locale comprenant :

- La contribution de base.
- La contribution individuelle de chaque variable.
- Le logit.
- La probabilité finale de panne.

Les contributions sont classées par importance absolue et permettent d'identifier les facteurs qui augmentent ou diminuent le risque estimé.

## Limites

1. **Données synthétiques :** les résultats ne démontrent pas une efficacité équivalente sur des machines industrielles réelles.
2. **Variables limitées :** certains facteurs, tels que l'historique des interventions, l'environnement et le type de machine, ne sont pas intégrés.
3. **Généralisation :** les performances peuvent se dégrader lorsque les relevés diffèrent des conditions d'entraînement.
4. **Fausses alertes :** le seuil retenu augmente le nombre d'alertes inutiles en échange d'une meilleure détection des pannes.
5. **Hypothèses économiques :** les coûts utilisés doivent être validés avant tout déploiement opérationnel.

## Usage prévu

MaintAI est destiné à l'aide à la décision en maintenance préventive et prédictive, à la priorisation des inspections et à l'analyse pédagogique des modèles de classification.

Il ne doit pas être utilisé comme système autonome de sécurité industrielle ni comme unique fondement d'une décision d'arrêt ou de remise en service d'une machine.

Toute décision critique nécessite une validation humaine et des contrôles complémentaires.
