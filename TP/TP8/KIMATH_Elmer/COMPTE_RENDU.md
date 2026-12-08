# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** À REMPLIR  ·  **Membres :** KIMATH Elmer  ·  **Date :** 08/12/2026

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                       ID              SIZE      MODIFIED
qwen3-embedding:0.6b       ac6da0dfba84    639 MB    31 minutes ago
qwen2.5:1.5b               65ec06548149    986 MB    32 minutes ago
qwen2.5vl:3b               fb90415cde1e    3.2 GB    5 weeks ago
qwen2.5:7b                 845dbda0ea48    4.7 GB    6 weeks ago
nomic-embed-text:latest    0a109f422b47    274 MB    6 weeks ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```============================ 73 passed, 4 warnings in 35.73s ============================
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : À REMPLIR  ·  Avec : À REMPLIR

Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    # TODO sprint 1 : trois champs, avec leurs règles (voir le polycopié)
    #   symptome      : une seule des valeurs surchauffe, vibration, bruit, fuite, arret, autre (Literal)
    #   urgence       : un entier de 1 à 3 (Field)
    #   temperature_c : un nombre entre -20 et 150, ou absent (None par défaut)
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    # TODO sprint 1 : au plus deux essais.
    #   1. envoyer la consigne au LLM : brut = llm(consigne)
    #   2. lire ET vérifier la réponse : Incident.model_validate_json(brut) ; si elle passe, la rendre
    #   3. si Pydantic lève ValidationError : ajouter l'erreur à la consigne, et recommencer une fois
    #   après deux échecs : raise ValueError("Le LLM n'a pas produit de JSON valide")
    for _ in range(2):
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)
        except ValidationError as erreur:
            consigne += f"\n\nRéponse invalide :\n{erreur.errors()[0]['msg']}\nCorrige le JSON."
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Sortie de `python -m maintai.llm "..."` pour deux messages, et le temps de réponse :

```
{"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}
```

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

À REMPLIR

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

À REMPLIR

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    # TODO sprint 2 : couper texte.split() en morceaux de `taille` mots, qui avancent de
    #   (taille - chevauchement) mots ; aucun mot ne doit être perdu ; un texte court donne un seul morceau
    mots = texte.split()
    if not mots:
        return []
    pas = taille - chevauchement
    debuts = range(0, max(len(mots) - chevauchement, 1), pas)
    return [" ".join(mots[i:i + taille]) for i in debuts]


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    # TODO sprint 2 :
    #   1. le vecteur de la question, ramené à la longueur 1 (embed, puis normaliser)
    #   2. un cosinus par morceau, en une seule opération (index.vecteurs @ ...)
    #   3. les indices des k plus grands scores, du plus grand au plus petit (np.argsort)
    #   4. pour chacun : la source et le texte du morceau, et son score arrondi à 3 chiffres
    q = normaliser(embed([question]))[0]
    scores = index.vecteurs @ q
    meilleurs = np.argsort(scores)[::-1][:k]
    return [
        {"source": index.morceaux[i]["source"], "texte": index.morceaux[i]["texte"],
         "score": round(float(scores[i]), 3)}
        for i in meilleurs
    ]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) :

```
> python -m maintai.rag.index
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 36 s -> C:\Users\lenovo\Desktop\EMSI\DevAppIntelligent\maintai-starter-tp8\index
> python -m maintai.rag.index --question "Que faire si la vibration dépasse 15 mm/s ?"
0.666  procedure_vibration.md           # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.635  procedure_vibration.md           et 15 mm/s, la machine reste en service mais une inspection est progra...
0.577  procedure_vibration.md           dans le registre de maintenance. La remise en service n'est autorisée ...
> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.60 (9/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : La bande transporteuse ne bouge plus, que vérifier en premier ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
> python -m maintai.rag.index --taille 30 --chevauchement 10
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 43 s -> C:\Users\lenovo\Desktop\EMSI\DevAppIntelligent\maintai-starter-tp8\index
> python -m maintai.rag.evaluate
hit@3 = 0.80 (12/15 questions)
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.53 (8/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
  ratée : Combien de temps faut-il pour recharger un chariot élévateur ?
> python -m maintai.rag.index --taille 150 --chevauchement 30
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 30 s -> C:\Users\lenovo\Desktop\EMSI\DevAppIntelligent\maintai-starter-tp8\index
> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
> python -m maintai.rag.evaluate -k 1
hit@1 = 0.67 (10/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : Que se passe-t-il si la pompe tourne sans eau ?
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 43 | 0,53 (8/15) | 0,80 (12/15) |
| 60, 15 | 55 | 36 | 0,60 (9/15) | 0,87 (13/15) |
| 150, 30 | 22 | 30 | 0,67 (10/15) | 0,87 (13/15) |

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

À REMPLIR

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md`.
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

## 5. Questions de compréhension

1. Le LLM est en paramètre pour pouvoir le remplacer par un faux LLM dans les tests. Sinon, la CI de GitHub essaierait d'appeler Ollama, qui n'y tourne pas, et les tests échoueraient.
2. Non. Le test utilise un faux LLM dont les réponses sont écrites à l'avance. Il prouve seulement que le code renvoie l'erreur et fait un second essai.
3. Chaque modèle a son propre espace de vecteurs. Comparer des vecteurs de deux modèles différents n'a pas de sens.
4. On ne peut pas le dire avec ce seul chiffre. Il faut le comparer aux autres scores du même modèle. Ici, les trois meilleurs pour la question sur la vibration allaient de 0,577 à 0,666, donc 0,40 paraît faible.

## 6. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?) :

À REMPLIR

## 7. Ce qui reste flou

À REMPLIR
