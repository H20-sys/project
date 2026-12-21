"""Schémas Pydantic des entrées et sorties de l'API (ils produisent la documentation OpenAPI)."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ComplaintText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=10, max_length=5000),
    Field(description="Texte libre de la réclamation, de 10 à 5 000 caractères."),
]

EXAMPLE_TEXT = (
    "I was charged a late fee on my credit card even though I paid before the due date, "
    "and the bank refuses to refund it."
)


class ErrorResponse(BaseModel):
    code: str = Field(examples=["UNAUTHORIZED"])
    message: str = Field(examples=["Jeton expiré."])
    request_id: str = Field(examples=["3f2b9c1e8d7a4b6c9e0f1a2b3c4d5e6f"])
    details: list[dict] | None = Field(default=None, description="Champs en erreur (422 seulement).")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - type de jeton OAuth2, pas un secret
    expires_in: int = Field(description="Durée de validité en secondes.", examples=[1800])
    role: str = Field(examples=["user"])


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"text": EXAMPLE_TEXT}]})
    text: ComplaintText


class ClassProbability(BaseModel):
    label: str = Field(examples=["credit_card"])
    label_fr: str = Field(examples=["Carte de crédit ou prépayée"])
    probability: float = Field(ge=0, le=1, examples=[0.87])


class Prediction(BaseModel):
    label: str = Field(examples=["credit_card"])
    label_fr: str = Field(examples=["Carte de crédit ou prépayée"])
    confidence: float = Field(ge=0, le=1, description="Probabilité de la classe prédite.", examples=[0.87])
    top3: list[ClassProbability] = Field(
        description="Les 3 classes les plus probables, de la plus probable à la moins probable."
    )


class PredictResponse(Prediction):
    model_version: str = Field(examples=["3"])
    request_id: str


class BatchPredictRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{"texts": [EXAMPLE_TEXT, "My mortgage servicer lost my loan modification documents again."]}]
        },
    )
    texts: list[ComplaintText] = Field(min_length=1, max_length=100, description="De 1 à 100 réclamations.")


class BatchPredictResponse(BaseModel):
    results: list[Prediction]
    count: int
    model_version: str
    request_id: str


class ClassLabel(BaseModel):
    label: str
    label_fr: str


class ModelInfo(BaseModel):
    name: str = Field(examples=["complaint-classifier"])
    version: str = Field(examples=["3"])
    alias: str | None = Field(default=None, examples=["champion"])
    source: str = Field(description="mlflow, local ou dummy.", examples=["mlflow"])
    trained_at: str | None = Field(default=None, examples=["2026-12-23T14:05:12+00:00"])
    metrics: dict[str, float] = Field(default_factory=dict, examples=[{"f1_macro_test": 0.84, "accuracy_test": 0.86}])
    classes: list[ClassLabel]
    run_id: str | None = None


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])


class ReadyResponse(BaseModel):
    status: str = Field(examples=["ready"])
    model_version: str = Field(examples=["3"])


class ReloadResponse(BaseModel):
    status: str = Field(examples=["reloaded"])
    previous_version: str | None = Field(examples=["2"])
    model: ModelInfo


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "text": EXAMPLE_TEXT,
                    "predicted_label": "bank_account",
                    "correct_label": "credit_card",
                    "model_version": "3",
                }
            ]
        },
    )
    text: ComplaintText
    predicted_label: str = Field(max_length=64)
    correct_label: str = Field(max_length=64, description="Classe correcte, parmi celles de GET /v1/model/info.")
    model_version: str | None = Field(default=None, max_length=64)


class FeedbackResponse(BaseModel):
    id: str
    stored_at: str
