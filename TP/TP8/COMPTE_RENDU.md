# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** G2 · **Membres :** Hiba Chefchaouni Moussaoui · **Date :** 08/12/2026

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    9 hours ago
qwen2.5:1.5b            65ec06548149    986 MB    9 hours ago
qwen2.5:3b              357c53fb659c    1.9 GB    20 hours ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
16 failed, 57 passed, 6 warnings in 58.57s
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides sans le schéma imposé ? Et avec ?

Sans : 2/5 · Avec : 5/5

Je pense que le schéma imposé permet de réduire les erreurs de format et d'obtenir des réponses JSON valides.

### Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str

    symptome: Literal[
        "surchauffe",
        "vibration",
        "bruit",
        "fuite",
        "arret",
        "autre"
    ]

    urgence: int = Field(ge=1, le=3)

    temperature_c: float | None = Field(
        default=None, ge=-20, le=150
    )


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Extrait et valide un incident avec deux essais maximum."""

    consigne = (
        "Extrais l'incident de ce message de technicien. "
        "Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )

    for tentative in range(2):
        brut = llm(consigne)

        try:
            return Incident.model_validate_json(brut)

        except ValidationError as err:
            erreur = err.errors()[0]["msg"]
            consigne += f"\nRéponse invalide : {erreur}"

    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Résultat des tests du sprint 1 :

```
10 passed in 0.42s
```

### Sortie de `python -m maintai.llm "..."` pour deux messages, et le temps de réponse :

```
Message : la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin

{"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}

Temps : 9.0441635 secondes

Message : Compresseur C2 : bruit métallique au démarrage, rien d'urgent

{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}

Temps : 5.2016584 secondes
```

### Résultats des cinq messages

| Machine | Symptôme | Urgence | Température | Temps (s) |
|---|---|---|---|---|
| Presse 3 | vibration | 3 | 85 °C | 9,04 |
| Compresseur C2 | bruit | 1 | null | 5,20 |
| Tour T1 | fuite | 2 | null | 4,88 |
| Convoyeur 4 | arret | 3 | null | 4,97 |
| Pompe P7 | autre | 2 | 62 °C | 4,94 |

Avec le schéma imposé, nous avons obtenu 5 réponses valides sur 5. Le temps moyen d'exécution est de 5,81 secondes.

Notre prédiction avec le schéma imposé est donc confirmée. Le résultat sans schéma reste à mesurer.

### Un incident valide mais faux que vous avez obtenu : le message, la réponse, et ce qui est faux.

**Message :** la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin.

**Réponse :**

```json
{
    "machine": "la presse 3",
    "symptome": "vibration",
    "urgence": 3,
    "temperature_c": 85.0
}
```

**Explication :** La réponse respecte le schéma JSON, mais elle est incomplète. Le modèle a retenu la vibration comme symptôme, sans représenter la surchauffe comme deuxième symptôme. Le formulaire ne permet de choisir qu'un seul symptôme.

Pydantic vérifie la structure et les contraintes du formulaire, mais ne vérifie pas si toutes les informations extraites sont correctes ou complètes.

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? Le meilleur hit@1 ? Pourquoi ?

Je pense que les morceaux de 30 mots auront un meilleur hit@1, car ils contiennent des informations plus précises.

Les morceaux de 150 mots pourraient avoir un meilleur hit@3, car ils contiennent plus de contexte et d'informations utiles.

### Vos fonctions `decouper` et `chercher` :

```python
def decouper(
    texte: str,
    taille: int = 60,
    chevauchement: int = 15
) -> list[str]:

    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")

    mots = texte.split()
    morceaux = []
    pas = taille - chevauchement

    for debut in range(0, len(mots), pas):
        fin = debut + taille

        morceau = " ".join(mots[debut:fin])
        morceaux.append(morceau)

        if fin >= len(mots):
            break

    return morceaux


def chercher(
    question: str,
    index: Index,
    embed: Embedder,
    k: int = 3
) -> list[dict]:

    q = normaliser(embed([question]))[0]

    scores = index.vecteurs @ q

    indices = np.argsort(scores)[::-1][:k]

    resultats = []

    for i in indices:
        morceau = index.morceaux[i]

        resultats.append({
            "source": morceau["source"],
            "texte": morceau["texte"],
            "score": round(float(scores[i]), 3)
        })

    return resultats
```

Résultat des tests du sprint 2 :

```
13 passed in 0.69s
```

### Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour vos deux tailles :

**Taille de 30 mots :**

```
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 49 s -> C:\Users\HP\Documents\MaintAI-Groupe\TP\TP8\index

hit@3 = 0.80 (12/15 questions)
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?

hit@1 = 0.53 (8/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
  ratée : Combien de temps faut-il pour recharger un chariot élévateur ?
```

**Taille de 150 mots :**

```
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 34 s -> C:\Users\HP\Documents\MaintAI-Groupe\TP\TP8\index

hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?

hit@1 = 0.67 (10/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : Que se passe-t-il si la pompe tourne sans eau ?
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 49 | 0,53 | 0,80 |
| 150, 30 | 22 | 34 | 0,67 | 0,87 |

### Analyse des résultats

Notre prédiction est partiellement confirmée.

Les morceaux de 150 mots donnent un meilleur hit@3, comme prévu. Cependant, ils donnent également un meilleur hit@1, contrairement à notre prédiction.

Les morceaux de 150 mots conservent davantage de contexte. Ils permettent de retrouver 13 questions sur 15 parmi les trois premiers résultats, contre 12 questions sur 15 pour les morceaux de 30 mots.

Le temps de construction de l'index est également plus faible avec les morceaux de 150 mots : 34 secondes contre 49 secondes.

### Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

**Question :** Où faut-il jeter les chiffons pleins d'huile ?

**Morceau retourné :** À relever avec la commande de recherche sur cette question.

**Explication :** Avec les morceaux de 150 mots, cette question n'a pas été retrouvée parmi les trois premiers résultats. Une raison possible est que les morceaux longs contiennent plusieurs informations différentes, ce qui peut réduire la précision de la recherche pour une question spécifique.

Cette hypothèse doit être vérifiée en examinant le morceau réellement retourné.

## 4. Décision : l'ADR 007 « taille des morceaux »

Nous retenons une taille de 150 mots avec un chevauchement de 30 mots.

Cette configuration donne les meilleurs résultats :

- Hit@1 : 0,67.
- Hit@3 : 0,87.
- Nombre de morceaux : 22.
- Temps de construction de l'index : 34 secondes.

Cette configuration améliore la qualité de la recherche et réduit le temps de construction de l'index.

Cependant, les morceaux plus longs augmentent la quantité de texte que le LLM devra traiter pendant la prochaine séance.

Cette décision est documentée dans le fichier `docs/adr/007-taille-des-morceaux.md`.

## 5. Questions de compréhension

**1. Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?**

Le LLM est passé en paramètre pour pouvoir le remplacer par un faux LLM pendant les tests. Cela permet de tester la fonction sans utiliser Ollama.

Sans cette méthode, les tests pourraient échouer dans la CI de GitHub, car le serveur Ollama et les modèles ne sont pas forcément disponibles.

**2. Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?**

Non. Ce test utilise un faux LLM avec des réponses préparées à l'avance. Il vérifie uniquement que notre fonction détecte une erreur et effectue une deuxième tentative. Il ne garantit pas que le vrai LLM corrigera son erreur.

**3. Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?**

Il faut utiliser le même modèle pour que les vecteurs des documents et des questions appartiennent au même espace vectoriel. Cela permet de calculer correctement la similarité cosinus.

Avec deux modèles différents, les vecteurs peuvent avoir des dimensions ou des représentations différentes, ce qui rend la comparaison incorrecte.

**4. Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?**

Pas forcément. Le score dépend du modèle d'embedding, de la question et des documents. Il faut comparer ce score avec les autres résultats et vérifier si le morceau contient réellement la réponse attendue.

## 6. Le rendu Git

- Branche : `tp8`
- Commits : à compléter après le commit.
- Lien de la pull request : à compléter après sa création.
- État de la CI : à vérifier sur GitHub.

Résultat final des tests en local :

```
73 passed, 6 warnings in 30.19s
```

Tous les tests passent en local. Les avertissements ne bloquent pas leur exécution.

## 7. Ce qui reste flou
