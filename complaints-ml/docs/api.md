# API de classification — guide d'utilisation

La documentation interactive (Swagger UI) est servie par l'API elle-même :

| Environnement | Swagger UI | Contrat OpenAPI |
|---|---|---|
| Développement direct | http://localhost:8000/docs | http://localhost:8000/openapi.json |
| Derrière Nginx (HTTPS) | https://localhost/api/docs | https://localhost/api/openapi.json |

Le contrat est aussi versionné dans [openapi.json](openapi.json). Un test vérifie qu'il correspond au code :
après une modification de l'API, le régénérer avec `python -m api.export_openapi`.

## Routes

| Méthode | Route | Rôle exigé | Description |
|---|---|---|---|
| GET | `/health` | — | L'API répond (liveness) |
| GET | `/ready` | — | Le modèle est chargé (readiness) ; 503 sinon |
| POST | `/v1/auth/token` | — | Obtenir un jeton JWT (formulaire OAuth2) |
| POST | `/v1/predict` | user, admin | Classer une réclamation |
| POST | `/v1/predict/batch` | user, admin | Classer de 1 à 100 réclamations |
| GET | `/v1/model/info` | user, admin | Version, métriques, date d'entraînement, classes |
| POST | `/v1/feedback` | user, admin | Corriger une prédiction (conservée 90 jours) |
| POST | `/v1/admin/reload` | admin | Recharger le modèle depuis l'alias `champion` |

## Exemples avec curl

Les exemples visent l'API derrière Nginx. En développement direct, remplacer `https://localhost/api` par
`http://localhost:8000` et retirer `-k`. L'option `-k` accepte le certificat autosigné de développement.

### 1. Obtenir un jeton

```bash
API=https://localhost/api
TOKEN=$(curl -sk -X POST "$API/v1/auth/token" \
  -d "username=agent" --data-urlencode "password=$USER_PASSWORD" | jq -r .access_token)
```

Réponse :

```json
{"access_token": "eyJhbGciOiJIUzI1NiIs...", "token_type": "bearer", "expires_in": 1800, "role": "user"}
```

Le jeton est valable **30 minutes**. Au-delà, l'API répond 401 : il faut se reconnecter.

### 2. Classer une réclamation

```bash
curl -sk -X POST "$API/v1/predict" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"text": "I was charged twice on my credit card for the same purchase and the bank refuses to refund me."}'
```

```json
{
  "label": "credit_card",
  "label_fr": "Carte de crédit ou prépayée",
  "confidence": 0.91,
  "top3": [
    {"label": "credit_card", "label_fr": "Carte de crédit ou prépayée", "probability": 0.91},
    {"label": "bank_account", "label_fr": "Compte bancaire", "probability": 0.05},
    {"label": "credit_reporting", "label_fr": "Rapport de crédit", "probability": 0.02}
  ],
  "model_version": "1",
  "request_id": "3f2b9c1e8d7a4b6c9e0f1a2b3c4d5e6f"
}
```

### 3. Classer un lot (jusqu'à 100 textes)

```bash
curl -sk -X POST "$API/v1/predict/batch" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"texts": ["My mortgage servicer lost my loan modification documents again.",
                 "A debt collector keeps calling me at work about a debt I already paid."]}'
```

La réponse contient `results` (une prédiction par texte, dans le même ordre), `count`, `model_version` et
`request_id`.

### 4. Informations sur le modèle

```bash
curl -sk "$API/v1/model/info" -H "Authorization: Bearer $TOKEN"
```

### 5. Corriger une prédiction

```bash
curl -sk -X POST "$API/v1/feedback" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"text": "...", "predicted_label": "bank_account", "correct_label": "credit_card", "model_version": "1"}'
```

### 6. Recharger le modèle (administrateur)

Après une promotion dans le registre MLflow (`python -m src.registry promote`) :

```bash
ADMIN_TOKEN=$(curl -sk -X POST "$API/v1/auth/token" \
  -d "username=admin" --data-urlencode "password=$ADMIN_PASSWORD" | jq -r .access_token)
curl -sk -X POST "$API/v1/admin/reload" -H "Authorization: Bearer $ADMIN_TOKEN"
# {"status": "reloaded", "previous_version": "1", "model_version": "2"}
```

Le script `scripts/reload_model.sh` fait les deux étapes.

## Erreurs

Toutes les erreurs ont la même forme, et le `request_id` est aussi renvoyé dans l'en-tête `X-Request-ID` :

```json
{"code": "UNAUTHORIZED", "message": "Jeton expiré.", "request_id": "3f2b9c1e8d7a4b6c9e0f1a2b3c4d5e6f"}
```

| Statut | Code | Cause |
|---|---|---|
| 401 | `UNAUTHORIZED` | Jeton absent, invalide ou expiré ; identifiants incorrects |
| 403 | `FORBIDDEN` | Rôle insuffisant (route d'administration) |
| 404 | `NOT_FOUND` | Route inconnue |
| 413 | `PAYLOAD_TOO_LARGE` | Corps de requête supérieur à 1 Mo |
| 422 | `VALIDATION_ERROR` | Texte de moins de 10 ou de plus de 5 000 caractères, lot vide ou de plus de 100 textes ; `details` liste les champs (sans recopier le texte) |
| 429 | `RATE_LIMITED` | Plus de 60 requêtes par minute et par utilisateur, ou plus de 10 tentatives de connexion par minute (par adresse IP et identifiant) ; en-tête `Retry-After` |
| 503 | `MODEL_UNAVAILABLE` | Aucun modèle chargé (registre injoignable au démarrage) |
| 500 | `INTERNAL_ERROR` | Erreur inattendue, détail uniquement dans les journaux |

## Traçabilité

Chaque requête reçoit un identifiant (`X-Request-ID`), repris dans la réponse et dans le journal JSON de
l'API. Un identifiant fourni par le client (32 à 64 caractères hexadécimaux ou UUID) est conservé, ce qui
permet de suivre une requête de Nginx jusqu'à l'API. Les journaux ne contiennent jamais le texte des
réclamations, les mots de passe ni les jetons.
