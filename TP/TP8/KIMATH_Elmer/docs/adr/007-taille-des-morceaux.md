# ADR 007 : taille des morceaux

## Contexte
MaintAI découpe les documents en morceaux avant de chercher. Nous avons mesuré trois tailles sur 15 questions.

| Taille, chevauchement | Morceaux | Index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 43 | 0,53 | 0,80 |
| 60, 15 | 55 | 36 | 0,60 | 0,87 |
| 150, 30 | 22 | 30 | 0,67 | 0,87 |

## Décision
Des morceaux de 150 mots avec un chevauchement de 30 mots.

## Raisons
C'est le meilleur hit@1, et le hit@3 est égal à celui de 60 mots.

## Conséquences
En séance 11, le LLM lira des morceaux plus longs : jusqu'à 450 mots pour 3 morceaux, contre 180 avec 60 mots. La réponse sera probablement plus lente.

## Limites
Avec 15 questions, l'écart de hit@1 entre 60 et 150 mots n'est que d'une question.
