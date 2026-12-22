
"""API MaintAI : prediction de panne et assistant de maintenance.

Lancement : uvicorn maintai.api.main:app --reload
"""

import time
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from maintai import __version__
from maintai.api.schemas import (
    ExplicationOut,
    HealthOut,
    MessageIn,
    PredictionOut,
    QuestionIn,
    SensorReading,
)
from maintai.api.security import require_admin, require_api_key
from maintai.config import get_settings
from maintai.explain import contributions
from maintai.llm import LLM, Incident, extraire_incident, ollama_incident
from maintai.monitoring import RequestStats, log_prediction, logger
from maintai.predict import Predictor
from maintai.rag.answer import Reponse, ollama_reponse, repondre
from maintai.rag.index import Embedder, Index, construire_index, ollama_embed

# ============================================================
# ETAT GLOBAL ET STATISTIQUES
# ============================================================

state: dict = {}
stats = RequestStats()


# ============================================================
# INITIALISATION DE L'APPLICATION
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Charger le modele et l'index au demarrage."""

    try:
        state["predictor"] = Predictor.load(get_settings())
    except FileNotFoundError:
        state["predictor"] = None

    try:
        state["index"] = Index.charger(get_settings().index_dir)
    except FileNotFoundError:
        state["index"] = None

    yield

    state.clear()


app = FastAPI(
    title="MaintAI API",
    version=__version__,
    description="Prediction de panne a partir de releves de capteurs.",
    lifespan=lifespan,
)


# ============================================================
# CONFIGURATION CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().cors_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


# ============================================================
# MIDDLEWARE DE MONITORING
# ============================================================

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Journaliser les requetes et mesurer leur duree."""

    start = time.perf_counter()

    response = await call_next(request)

    duration_ms = (time.perf_counter() - start) * 1000

    stats.record(response.status_code, duration_ms)

    logger.info(
        "%s %s %d %.1f ms",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )

    return response


# ============================================================
# ROUTEUR API V1
# ============================================================

router = APIRouter(
    prefix="/v1",
    dependencies=[Depends(require_api_key)],
)


# ============================================================
# DEPENDANCES POUR LE RAG ET LES LLM
# ============================================================

def get_embed() -> Embedder:
    return ollama_embed


def get_llm_reponse() -> LLM:
    return ollama_reponse


def get_llm_incident() -> LLM:
    return ollama_incident


Role = Annotated[str, Depends(require_api_key)]
Embed = Annotated[Embedder, Depends(get_embed)]
LlmReponse = Annotated[LLM, Depends(get_llm_reponse)]
LlmIncident = Annotated[LLM, Depends(get_llm_incident)]


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    """Verifier l'etat de l'API."""

    return HealthOut(
        status="ok",
        model_loaded=state.get("predictor") is not None,
    )


# ============================================================
# STATISTIQUES
# ============================================================

@app.get("/stats")
def get_stats() -> dict:
    """Retourner les statistiques des requetes."""

    return stats.summary()


# ============================================================
# PREDICTION DE PANNE
# ============================================================

@router.post("/predict", response_model=PredictionOut)
def predict(reading: SensorReading) -> PredictionOut:
    """Predire le risque de panne d'une machine."""

    predictor = state.get("predictor")

    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Modele non charge : lancez "
                "python -m maintai.train puis redemarrez l'API"
            ),
        )

    releve = reading.model_dump()

    result = predictor.predict(releve)

    log_prediction(
        get_settings().predictions_log,
        releve,
        result,
    )

    return PredictionOut(**result)


# ============================================================
# TP10 - SPRINT 2 : EXPLICABILITE DU MODELE
# ============================================================

@router.post("/explain", response_model=ExplicationOut)
def explain(reading: SensorReading) -> ExplicationOut:
    """Expliquer la probabilite de panne d'un releve."""

    predictor = state.get("predictor")

    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Modele non charge : lancez "
                "python -m maintai.train puis redemarrez l'API"
            ),
        )

    releve = reading.model_dump()

    resultat = contributions(
        predictor.model,
        releve,
    )

    return ExplicationOut(**resultat)


# ============================================================
# TP9 - ASSISTANT RAG
# ============================================================

@router.post("/question", response_model=Reponse)
def question(
    body: QuestionIn,
    role: Role,
    embed: Embed,
    llm: LlmReponse,
) -> Reponse:
    """Repondre a une question avec les documents autorises."""

    index = state.get("index")

    if index is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Index absent : lancez "
                "python -m maintai.rag.index"
            ),
        )

    return repondre(
        body.question,
        index,
        embed,
        llm,
        role=role,
    )


# ============================================================
# TP8 - EXTRACTION D'INCIDENT
# ============================================================

@router.post("/incident", response_model=Incident)
def incident(
    body: MessageIn,
    llm: LlmIncident,
) -> Incident:
    """Transformer un message en incident structure."""

    try:
        return extraire_incident(
            body.message,
            llm,
        )

    except ValueError as err:
        raise HTTPException(
            status_code=502,
            detail=str(err),
        ) from err


# ============================================================
# TP9 - REINDEXATION ADMINISTRATEUR
# ============================================================

@router.post(
    "/reindex",
    dependencies=[Depends(require_admin)],
)
def reindex(embed: Embed) -> dict:
    """Reconstruire l'index documentaire."""

    settings = get_settings()

    index = construire_index(
        settings.corpus_dir,
        embed,
    )

    index.enregistrer(settings.index_dir)

    state["index"] = index

    return {
        "morceaux": len(index.morceaux),
        "phrases_retirees": index.retirees,
    }


# ============================================================
# ENREGISTREMENT DES ROUTES
# ============================================================

app.include_router(router)
