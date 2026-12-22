# Sécurité — mesures et vérification OWASP API Security Top 10 (2023)

Responsable : C (backend et sécurité), avec E pour l'infrastructure.

## Mesures en place

| Domaine | Mesure | Où |
|---|---|---|
| Authentification | JWT HS256 signé, émetteur vérifié, expiration 30 min, identifiant unique (`jti`) | `api/security.py` |
| Mots de passe | Hachage argon2id ; comparaison en temps constant, y compris pour un identifiant inconnu (pas d'énumération par mesure du temps) | `api/security.py` |
| Autorisation | Rôles `user` et `admin` vérifiés sur chaque route ; rechargement du modèle réservé à `admin` | `api/security.py`, `api/main.py` |
| Limitation de débit | 60 requêtes/min par utilisateur, 10 tentatives de connexion/min par IP et identifiant ; 429 + `Retry-After` | `api/ratelimit.py` |
| Validation | Pydantic : texte de 10 à 5 000 caractères, lots de 1 à 100 ; corps limité à 1 Mo (413), y compris en transfert *chunked* | `api/schemas.py`, `api/middleware.py` |
| Erreurs | Format unique `{code, message, request_id}` ; jamais de trace ni de valeur saisie dans la réponse | `api/errors.py` |
| Journaux | JSON structuré ; champs interdits filtrés (texte, mot de passe, jeton) ; identifiant de requête | `api/logging_config.py` |
| Secrets | Variables d'environnement seulement ; `.env` ignoré par Git ; démarrage refusé si la clé JWT fait moins de 32 caractères ou si un mot de passe manque ; modèle factice interdit en production | `api/config.py`, `scripts/generate_env.py` |
| CORS | Origines explicites (`CORS_ORIGINS`), jamais `*` | `api/main.py` |
| Transport | HTTPS par Nginx : TLS 1.2 et 1.3, HSTS, redirection HTTP -> HTTPS, `server_tokens off` | `docker/nginx/nginx.conf` |
| En-têtes | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` | `docker/nginx/nginx.conf` |
| Conteneurs | Images minces, utilisateur non root (uid 10001) ; en production : système de fichiers en lecture seule, `cap_drop: ALL`, `no-new-privileges`, limites mémoire | `docker/`, `docker-compose.prod.yml` |
| Réseau | Seul Nginx est exposé ; PostgreSQL, MLflow et l'API sont sur un réseau interne sans accès Internet | `docker-compose.prod.yml` |
| Données | Narratifs déjà anonymisés par le CFPB ; corrections des utilisateurs purgées après 90 jours | `api/feedback.py` |

## Analyses automatiques (CI)

| Outil | Cible | Règle de blocage |
|---|---|---|
| Bandit | Code Python (`src`, `api`, `ui`) | Sévérité moyenne ou plus |
| pip-audit | Dépendances épinglées (`requirements/*.txt`) | Toute vulnérabilité connue, sauf celles acceptées ci-dessous |
| Gitleaks | Historique Git du dossier `complaints-ml/` | Tout secret détecté, sauf les faux positifs vérifiés listés dans `.gitleaksignore` (empreinte par détection) |
| Trivy | Images Docker (api, ui, train, mlflow) | **0 vulnérabilité critique** corrigeable ; les hautes sont publiées en rapport, à corriger ou justifier ci-dessous. Les paquets Debian sont mis à jour à chaque construction (`apt-get upgrade`). Exceptions dans `.trivyignore` |

### Vulnérabilités de dépendances acceptées (pip-audit)

Chaque exception est listée dans la variable `PIP_AUDIT_IGNORE` du workflow
`.github/workflows/complaints-ml-ci.yml` et retirée dès qu'une version corrigée existe.

| Identifiant | Paquet | Justification | Échéance |
|---|---|---|---|
| GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940) | Pillow 13.0.0 (dépendance de Streamlit, MLflow et matplotlib) | Plantage possible d'`ImageMath` sur une image TIFF piégée. Aucune version corrigée publiée (alerte du 22/12/2026). Le projet ne traite aucune image : l'interface n'importe que des CSV (`type=["csv"]`) et aucun code n'appelle `ImageMath`. Risque : nul en l'état. | Revoir chaque semaine ; mettre à jour Pillow et retirer l'exception dès la version corrigée |
| PYSEC-2026-4403, 4404, 4405, 4406 (GHSA-8w9h-qcf8-jg86, GHSA-gxwc-9pfr-x84p, GHSA-xx49-6mph-j9xm, GHSA-x24x-6cph-g679) | orjson 3.13.0 (dépendance obligatoire de DVC : `dvc-data`, `sqltrie`) | Débordements de tampon à la sérialisation, collision de clés et lecture après libération à la lecture JSON. Aucune version corrigée (alertes des 8 et 10/12/2026, toutes les versions récentes touchées). orjson n'est présent que dans l'image `train` (pas dans l'API ni l'interface), où DVC lit ses propres métadonnées et les fichiers du projet : aucune donnée contrôlée par un tiers. Risque : faible. | Revoir chaque semaine ; mettre à jour DVC et orjson et retirer l'exception dès la version corrigée |

### Vulnérabilités hautes acceptées (Trivy)

| Identifiant | Image | Justification | Échéance |
|---|---|---|---|
| _aucune à ce jour_ | | | |

## OWASP API Security Top 10 (2023)

| Risque | Statut | Mesure | Test |
|---|---|---|---|
| API1 — Autorisation au niveau objet (BOLA) | Non applicable | L'API n'expose aucune ressource par identifiant : un utilisateur ne peut lire les données d'un autre | — |
| API2 — Authentification défaillante | Couvert | JWT court, signature et émetteur vérifiés, argon2, limite sur la connexion, pas d'énumération des comptes | `tests/api/test_auth_security.py` (jeton expiré, falsifié, mauvais émetteur, `alg: none`) |
| API3 — Autorisation au niveau propriété | Couvert | Schémas de réponse Pydantic explicites : aucun champ interne exposé ; champ inconnu en entrée refusé (422) | `tests/api/test_auth_security.py::test_unknown_input_field_is_rejected` |
| API4 — Consommation illimitée de ressources | Couvert | Débit limité par utilisateur, taille des textes, des lots et du corps bornée, mémoire des conteneurs limitée | `tests/api/test_routes.py` (413, 422, 429) |
| API5 — Autorisation au niveau fonction | Couvert | `require_admin` sur `/v1/admin/reload` | Test 403 avec un jeton `user` |
| API6 — Accès illimité aux flux métier sensibles | Couvert | Connexion limitée par IP et identifiant ; prédiction limitée par utilisateur | Test 429 sur la connexion |
| API7 — Falsification de requête côté serveur (SSRF) | Non applicable | L'API n'appelle aucune URL fournie par l'utilisateur ; l'URI MLflow vient de la configuration | — |
| API8 — Mauvaise configuration de sécurité | Couvert | HTTPS, en-têtes, CORS restreint, erreurs sans trace, configuration validée au démarrage, conteneurs durcis | Tests CORS et format d'erreur, smoke test HTTPS |
| API9 — Gestion incorrecte de l'inventaire | Couvert | Routes versionnées (`/v1`), contrat OpenAPI versionné et vérifié en CI | `tests/api/test_openapi_contract.py` |
| API10 — Consommation non sûre d'API tierces | Couvert | Seule dépendance externe : le registre MLflow interne ; échec de chargement = 503, sans plantage | Test `/ready` en 503 |

## Signaler une vulnérabilité

Ouvrir une issue privée (*Security advisory*) sur le dépôt, ou contacter C. Ne jamais publier de secret
dans une issue, même expiré.
