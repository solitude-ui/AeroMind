# RAG tool for the agent: retrieves airline policy evidence locally.
import json
import logging
import os

import httpx
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

# Optional remote RAG service URL
RAG_API_URL = os.getenv("RAG_API_URL")

MAX_CHUNK_CHARS = 1200


def _remote_configured() -> bool:
    url = (RAG_API_URL or "").strip()
    if not url.startswith(("http://", "https://")):
        return False
    # Ignore the old placeholder URL
    return "your-confirmed-rag-path" not in url


def _format_local(pipeline_result: dict, query: str) -> dict:
    if pipeline_result.get("status") != "CONTEXT_READY":
        return {
            "status": pipeline_result.get("status", "NO_RESULTS"),
            "query": query,
            "message": pipeline_result.get(
                "message",
                "No relevant airline policy evidence was found.",
            ),
            "results": [],
        }

    results = []
    for item in pipeline_result.get("context", []):
        text = str(item.get("policy_text") or "").strip()
        if len(text) > MAX_CHUNK_CHARS:
            text = text[:MAX_CHUNK_CHARS].rsplit(" ", 1)[0] + " ..."
        source_ids = item.get("source_ids", [])
        source_references = []
        for citation in pipeline_result.get("citations", []):
            if citation.get("citation_id") in source_ids:
                source_references.append({
                    "citation_id": citation.get("citation_id"),
                    "source_reference": citation.get("source_reference"),
                })
        results.append({
            "chunk_id": item.get("chunk_id"),
            "text": text,
            "airline": item.get("airline"),
            "category": item.get("category"),
            "travel_scope": item.get("travel_scope"),
            "similarity_score": item.get("similarity_score"),
            "source_ids": source_ids,
            "source_references": source_references,
        })

    return {
        "status": "success",
        "query": query,
        "results": results,
        "citations": pipeline_result.get("citations", []),
        "note": "Answer only from these policy chunks and cite the source_ids.",
    }


def _retrieve_local(query: str, airline=None, category=None, top_k=4) -> dict:
    from ..rag.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    result = pipeline.run(
        question=query,
        airline=airline or None,
        category=category or None,
        top_k=top_k,
    )
    return _format_local(result, query)


def _retrieve_remote(query: str) -> dict:
    response = httpx.post(
        RAG_API_URL,
        json={"query": query},
        timeout=20.0,
    )
    if response.status_code >= 400:
        response.raise_for_status()
    return {
        "status": "success",
        "query": query,
        "results": response.json(),
    }


@tool
def retrieve_travel_information(
    query: str,
    airline: str = "",
    category: str = "",
    top_k: int = 4,
) -> dict:
    """Retrieve airline policy evidence from the RAG vector database.

    Use this tool for baggage allowance, cancellation or refund rules,
    check-in rules and travel FAQ questions.
    Args:
        query: the user's policy question in natural language.
        airline: optional airline name, e.g. IndiGo, Air India, SpiceJet.
        category: optional policy category: baggage, cancellation_refund,
            checkin or travel_faqs.
        top_k: number of policy chunks to return (default 4).
    Returns policy chunks with source references. Answer only from the
    returned chunks and cite their source_ids. Never invent policy rules.
    """
    if _remote_configured():
        try:
            return _retrieve_remote(query)
        except (httpx.TimeoutException, httpx.HTTPError, ValueError) as error:
            logger.warning("Remote RAG failed, using local pipeline: %s", error)

    try:
        return _retrieve_local(
            query,
            airline=airline or None,
            category=category or None,
            top_k=max(1, min(int(top_k or 4), 8)),
        )
    except ValueError as error:
        return {
            "status": "error",
            "query": query,
            "message": str(error),
            "results": [],
        }
    except Exception as error:  # noqa: BLE001
        logger.exception("Local RAG retrieval failed")
        return {
            "status": "error",
            "query": query,
            "message": f"RAG retrieval failed: {error}",
            "results": [],
        }
