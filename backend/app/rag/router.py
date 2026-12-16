
# ============================================================
# AEROMIND - FASTAPI RAG ROUTER
# ============================================================

import logging

from functools import lru_cache

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, ConfigDict

from .pipeline import RAGPipeline
from .vector_store import VectorStore
from .retriever import AIRLINES, CATEGORIES


logger = logging.getLogger(__name__)


# Create an independent RAG API router

router = APIRouter(
    prefix="/rag",
    tags=["RAG"]
)


# Define the request schema compatible with Member 2

class RAGRequest(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        allow_inf_nan=False
    )

    query: str = Field(
        ...,
        min_length=1,
        max_length=5000
    )

    airline: str | None = None

    category: str | None = None

    top_k: int = Field(
        default=5,
        ge=1,
        le=50
    )

    min_similarity: float | None = Field(
        default=None,
        ge=-1,
        le=1
    )

    query_embedding: list[float] | None = Field(
        default=None,
        min_length=1,
        max_length=10000
    )

    model_name: str | None = None


# Initialize the RAG pipeline only when required

@lru_cache(maxsize=1)
def get_pipeline():

    return RAGPipeline()


# Endpoint 1: Check RAG database status

@router.get("/status")
def rag_status():

    try:

        store = VectorStore()

        status = store.get_status()

        return {
            "service": "AeroMind RAG",
            "status": status["status"],
            "collection_name": status["collection_name"],
            "stored_vectors": status["stored_vectors"],
            "distance_metric": status["distance_metric"],
            "embedding_model": status["embedding_model"],
            "production_ready": False,
            "gemini_api_calls": 0
        }

    except Exception:

        logger.exception("RAG status check failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to check RAG service status."
        )


# Endpoint 2: List supported airlines

@router.get("/airlines")
def get_airlines():

    return {
        "total_airlines": len(AIRLINES),
        "airlines": AIRLINES
    }


# Endpoint 3: List supported policy categories

@router.get("/categories")
def get_categories():

    return {
        "total_categories": len(CATEGORIES),
        "categories": CATEGORIES
    }


# Endpoint 4: Retrieve airline policy evidence

@router.post("/retrieve")
def retrieve_policy(request: RAGRequest):

    try:

        # Validate embedding and model configuration

        if (
            (request.query_embedding is None)
            != (request.model_name is None)
        ):

            raise ValueError(
                "Query embedding and model name "
                "must be provided together."
            )

        # Connect the incoming API query to the RAG pipeline

        pipeline = get_pipeline()

        result = pipeline.run(
            question=request.query,
            query_embedding=request.query_embedding,
            model_name=request.model_name,
            airline=request.airline,
            category=request.category,
            top_k=request.top_k,
            min_similarity=request.min_similarity
        )

        # Return context and source citations
        # Do not generate unsupported answers

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except Exception:

        logger.exception("RAG retrieval failed")

        raise HTTPException(
            status_code=500,
            detail="RAG retrieval service failed."
        )
