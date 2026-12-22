# ADR 007 : Taille des morceaux

Date : 08/12/2026 · Auteurs : Hiba Chefchaouni Moussaoui

## Contexte

Dans le projet MaintAI, les documents techniques sont divisés en morceaux pour faciliter la recherche sémantique. Il faut choisir une taille qui permet de retrouver les bonnes informations tout en limitant le coût de traitement du LLM.

## Options étudiées

1. **30 mots avec un chevauchement de 10 mots :** cette configuration produit 118 morceaux en 49 secondes. Le hit@1 est de 0,53 et le hit@3 est de 0,80. Les morceaux sont courts, mais ils peuvent manquer de contexte.

2. **150 mots avec un chevauchement de 30 mots :** cette configuration produit 22 morceaux en 34 secondes. Le hit@1 est de 0,67 et le hit@3 est de 0,87. Les morceaux contiennent plus de contexte, mais ils donnent plus de texte au LLM.

## Décision

Nous retenons les morceaux de 150 mots avec un chevauchement de 30 mots.

Cette configuration donne les meilleurs résultats avec un hit@1 de 67 % et un hit@3 de 87 %. Elle permet également de construire l'index plus rapidement.

## Conséquences

Cette décision améliore la qualité de la recherche et réduit le nombre de morceaux à indexer.

Cependant, les morceaux plus longs augmentent la quantité de texte que le LLM devra traiter lors de la prochaine séance.

Il faudra surveiller le temps de réponse du LLM, le coût de traitement et la pertinence des passages retrouvés.