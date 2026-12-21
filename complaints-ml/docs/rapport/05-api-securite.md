# 5. API et sécurité

## 5.1 Contrat

L'API REST est développée avec FastAPI. Son contrat OpenAPI est **versionné** (`docs/openapi.json`) et un
test vérifie à chaque exécution de la CI qu'il correspond exactement au code : toute modification de l'API
doit être assumée en régénérant le contrat (`python -m api.export_openapi`). La documentation interactive
(Swagger UI) est servie sur `/api/docs`.

| Méthode | Route | Rôle | Réponse |
|---|---|---|---|
| GET | `/health` | — | Le processus répond |
| GET | `/ready` | — | Le modèle est chargé (sinon 503) |
| POST | `/v1/auth/token` | — | Jeton JWT (formulaire OAuth2) |
| POST | `/v1/predict` | user, admin | Classe, libellé français, confiance, 3 classes les plus probables, version du modèle |
| POST | `/v1/predict/batch` | user, admin | Même résultat pour 1 à 100 textes |
| GET | `/v1/model/info` | user, admin | Nom, version, alias, date d'entraînement, métriques, classes |
| POST | `/v1/feedback` | user, admin | Correction d'une prédiction, conservée 90 jours |
| POST | `/v1/admin/reload` | admin | Recharge le champion depuis le registre |

Les routes métier sont versionnées (`/v1`) : une évolution incompatible ouvrira `/v2` sans casser les
clients existants. Le guide d'utilisation avec exemples `curl` est dans [docs/api.md](../api.md).

## 5.2 Erreurs et traçabilité

Toutes les erreurs ont la même forme, quel que soit leur origine (validation, sécurité, erreur interne) :

```json
{"code": "RATE_LIMITED", "message": "Trop de requêtes.", "request_id": "3f2b9c1e8d7a4b6c9e0f1a2b3c4d5e6f"}
```

Le `request_id` est aussi renvoyé dans l'en-tête `X-Request-ID` et écrit dans le journal JSON de l'API :
un agent qui signale un problème donne cet identifiant, et l'exploitant retrouve la requête. Les erreurs de
validation (422) listent les champs en cause **sans recopier la valeur saisie**, et les erreurs internes
(500) ne renvoient jamais de trace.

Les journaux sont structurés (un objet JSON par ligne) et ne contiennent jamais le texte d'une réclamation,
un mot de passe ou un jeton : un filtre retire ces champs même si un développeur les ajoute par erreur.

## 5.3 Authentification et autorisation

- **Mots de passe** hachés avec **argon2id**. Pour un identifiant inconnu, l'API vérifie quand même un
  hachage factice : le temps de réponse ne révèle pas si un compte existe.
- **Jetons JWT** signés (HS256), valables **30 minutes**, avec émetteur, date d'émission et identifiant
  unique vérifiés. Un jeton expiré, falsifié, signé avec une autre clé, d'un autre émetteur ou non signé
  (`alg: none`) est refusé (401).
- **Rôles** : `user` (agents) et `admin`. Le rôle est vérifié sur chaque route ; un agent qui appelle
  `/v1/admin/reload` reçoit 403.
- **Secrets** : uniquement dans les variables d'environnement (`.env`, ignoré par Git, généré par
  `scripts/generate_env.py`). L'API **refuse de démarrer** si la clé JWT fait moins de 32 caractères, si un
  mot de passe manque, ou si le modèle factice est configuré en production.

## 5.4 Protection contre les abus

| Mesure | Valeur | Réponse |
|---|---|---|
| Débit par utilisateur (fenêtre glissante) | 60 requêtes par minute | 429 et `Retry-After` |
| Tentatives de connexion par IP et identifiant | 10 par minute | 429 |
| Taille d'une réclamation | 10 à 5 000 caractères | 422 |
| Taille d'un lot | 1 à 100 textes | 422 |
| Taille du corps de requête | 1 Mo, y compris en transfert *chunked* | 413 |
| Champs inconnus dans une requête | Refusés | 422 |
| Origines CORS | Liste explicite, jamais `*` | Requête refusée par le navigateur |

## 5.5 Checklist OWASP API Security Top 10 (2023)

| Risque | Statut | Mesure principale |
|---|---|---|
| API1 Autorisation au niveau objet | Non applicable | Aucune ressource adressée par identifiant |
| API2 Authentification défaillante | Couvert | JWT court et vérifié, argon2, limite de connexion |
| API3 Autorisation au niveau propriété | Couvert | Schémas de réponse explicites, champs inconnus refusés |
| API4 Consommation illimitée de ressources | Couvert | Débit, tailles de texte, de lot et de corps bornés |
| API5 Autorisation au niveau fonction | Couvert | Rôle `admin` exigé pour le rechargement |
| API6 Flux métier sensibles | Couvert | Connexion et prédiction limitées |
| API7 SSRF | Non applicable | Aucune URL fournie par l'utilisateur n'est appelée |
| API8 Mauvaise configuration | Couvert | HTTPS, en-têtes, CORS, configuration validée au démarrage |
| API9 Inventaire | Couvert | Routes versionnées, contrat vérifié en CI |
| API10 API tierces | Couvert | Seul le registre interne est appelé ; échec = 503 |

Le détail (fichier de chaque mesure, test correspondant) est dans [docs/securite.md](../securite.md).

## 5.6 Sécurité de l'infrastructure et de la chaîne logicielle

- **HTTPS** par Nginx (TLS 1.2 et 1.3), HSTS, redirection de HTTP, en-têtes `X-Content-Type-Options`,
  `X-Frame-Options`, `Referrer-Policy`, version de Nginx masquée.
- **Conteneurs** non root ; en production, système de fichiers en lecture seule, toutes les capacités Linux
  retirées, `no-new-privileges`, limites mémoire ; API, MLflow et base sur un réseau sans accès à Internet.
- **Analyses en CI** : Bandit (code), pip-audit (dépendances), Gitleaks (secrets dans tout l'historique),
  Trivy (images : 0 vulnérabilité critique exigée).

**À compléter (C)** : résultats des scans de la version livrée (nombre de vulnérabilités hautes, et
justification de celles qui sont acceptées).
