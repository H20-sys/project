# Rapport — Classification de réclamations clients

Le rapport (30 à 40 pages) s'écrit au fil du projet, en Markdown, un fichier par chapitre. Chaque membre
rédige les chapitres de son périmètre à chaque jalon ; A assure la cohérence d'ensemble (rédacteur en chef).

Les chapitres ci-dessous sont des **premiers jets** : les chiffres viennent des exécutions réelles
(`dvc metrics show`, MLflow, CI). Les passages marqués **À compléter** demandent des éléments que seule
l'équipe peut fournir (captures, planning réel, difficultés rencontrées, retours de recette).

| Chapitre | Fichier | Rédacteur | Relecteur |
|---|---|---|---|
| 1. Introduction, contexte et objectifs | [01-introduction.md](01-introduction.md) | B | A |
| 2. Données et analyse exploratoire | [02-donnees.md](02-donnees.md) | A | B |
| 3. Modélisation, résultats et analyse des erreurs | [03-modelisation.md](03-modelisation.md) | A | B |
| 4. Architecture technique | [04-architecture.md](04-architecture.md) | E | C |
| 5. API et sécurité (checklist OWASP) | [05-api-securite.md](05-api-securite.md) | C | E |
| 6. MLOps : DVC, MLflow, intégration continue | [06-mlops.md](06-mlops.md) | B | A |
| 7. Tests et résultats chiffrés | [07-tests.md](07-tests.md) | E | D |
| 8. Déploiement | [08-deploiement.md](08-deploiement.md) | E | D |
| 9. Gestion de projet | [09-gestion-projet.md](09-gestion-projet.md) | B | Tous |
| 10. Conclusion et perspectives | [10-conclusion.md](10-conclusion.md) | A | Tous |
| Annexes | [annexes.md](annexes.md) | Tous | B |

## Export PDF

```bash
pandoc docs/rapport/0*.md docs/rapport/10-conclusion.md docs/rapport/annexes.md \
  --resource-path=docs/rapport -o rapport.pdf \
  --toc --number-sections -V lang=fr -V geometry:margin=2.5cm --pdf-engine=xelatex
```

Les schémas Mermaid s'exportent en images avec `mmdc` (mermaid-cli) avant la conversion, ou sont rendus
directement par GitHub pour la lecture en ligne.
