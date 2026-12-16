
# ============================================================
# AEROMIND - AIRLINE POLICY RETRIEVER
# ============================================================

import json
import math
import re

from backend.app.rag.vector_store import VectorStore


# Supported airline metadata values

AIRLINES = [
    "Air_India",
    "Air_India_Express",
    "IndiGo",
    "Akasa_Air",
    "SpiceJet",
    "Star_Air",
    "Alliance_Air",
    "Fly91"
]


# Supported policy categories

CATEGORIES = [
    "baggage",
    "cancellation_refund",
    "checkin",
    "travel_faqs"
]


def normalize(value):

    # Normalize filter values

    return re.sub(
        r"[^a-z0-9]",
        "",
        value.lower()
    )


def resolve_filter(value, supported_values):

    # Match user-provided filters with stored metadata

    if value is None:
        return None

    normalized = normalize(value)

    for item in supported_values:

        if normalize(item) == normalized:
            return item

    raise ValueError(
        f"Unsupported filter: {value}"
    )


def decode_metadata(metadata):

    # Restore serialized metadata fields

    decoded = dict(metadata or {})

    for key in [
        "source_references",
        "conditions"
    ]:

        value = decoded.get(key)

        if isinstance(value, str):

            try:
                decoded[key] = json.loads(value)

            except json.JSONDecodeError:
                decoded[key] = value

    return decoded


class PolicyRetriever:

    def __init__(self, vector_store=None):

        # Initialize vector storage connection

        self.store = (
            vector_store
            if vector_store is not None
            else VectorStore()
        )

    def retrieve(
        self,
        query_embedding=None,
        model_name=None,
        airline=None,
        category=None,
        top_k=5,
        min_similarity=None
    ):

        # Validate retrieval parameters

        if not isinstance(top_k, int) or not 1 <= top_k <= 50:

            raise ValueError(
                "top_k must be between 1 and 50"
            )

        if min_similarity is not None:

            if not -1 <= min_similarity <= 1:

                raise ValueError(
                    "Similarity threshold must be between -1 and 1"
                )

        # Normalize airline and category filters

        airline = resolve_filter(
            airline,
            AIRLINES
        )

        category = resolve_filter(
            category,
            CATEGORIES
        )

        filters = {
            "airline": airline,
            "category": category
        }

        # Check vector database availability

        status = self.store.get_status()

        if status["stored_vectors"] == 0:

            return {
                "status": "EMBEDDINGS_PENDING",
                "message": (
                    "Vector database is initialized, "
                    "but policy embeddings are not available."
                ),
                "filters": filters,
                "retrieved_count": 0,
                "results": []
            }

        # Require query embedding for actual retrieval

        if query_embedding is None or not model_name:

            return {
                "status": "QUERY_EMBEDDING_REQUIRED",
                "filters": filters,
                "retrieved_count": 0,
                "results": []
            }

        # Execute similarity search

        response = self.store.search(
            query_embedding=query_embedding,
            model_name=model_name,
            top_k=top_k,
            airline=airline,
            category=category
        )

        if response["status"] != "SUCCESS":

            return {
                "status": response["status"],
                "filters": filters,
                "retrieved_count": 0,
                "results": []
            }

        raw = response["results"]

        ids = raw["ids"][0]
        documents = raw["documents"][0]
        metadatas = raw["metadatas"][0]
        distances = raw["distances"][0]

        results = []

        # Process retrieved policy chunks

        for chunk_id, text, metadata, distance in zip(
            ids,
            documents,
            metadatas,
            distances
        ):

            distance = float(distance)

            if not math.isfinite(distance):
                continue

            # Convert cosine distance to similarity

            similarity = max(
                -1.0,
                min(1.0, 1.0 - distance)
            )

            # Apply optional relevance threshold

            if (
                min_similarity is not None
                and similarity < min_similarity
            ):
                continue

            metadata = decode_metadata(metadata)

            results.append({
                "chunk_id": chunk_id,
                "record_id": metadata.get("record_id"),
                "text": text,
                "airline": metadata.get("airline"),
                "category": metadata.get("category"),
                "travel_scope": metadata.get("travel_scope"),
                "retrieval_layer": metadata.get(
                    "retrieval_layer"
                ),
                "conditions": metadata.get(
                    "conditions", []
                ),
                "source_references": metadata.get(
                    "source_references", []
                ),
                "similarity_score": round(
                    similarity, 6
                ),
                "cosine_distance": round(
                    distance, 6
                ),
                "metadata": metadata,
                "requires_answer_validation": True
            })

        # Rank results by similarity score

        results.sort(
            key=lambda item: item["similarity_score"],
            reverse=True
        )

        return {
            "status": (
                "SUCCESS"
                if results
                else "NO_RELEVANT_RESULTS"
            ),
            "filters": filters,
            "retrieved_count": len(results),
            "results": results,
            "production_ready": False
        }


if __name__ == "__main__":

    retriever = PolicyRetriever()

    print("=" * 60)
    print("AEROMIND POLICY RETRIEVER")
    print("=" * 60)

    # Test supported airline filters

    assert resolve_filter(
        "Air India",
        AIRLINES
    ) == "Air_India"

    assert resolve_filter(
        "Air India Express",
        AIRLINES
    ) == "Air_India_Express"

    assert resolve_filter(
        "indigo",
        AIRLINES
    ) == "IndiGo"

    print("Airline filter validation: PASSED")

    # Test supported category filters

    assert resolve_filter(
        "Check-in",
        CATEGORIES
    ) == "checkin"

    assert resolve_filter(
        "Cancellation Refund",
        CATEGORIES
    ) == "cancellation_refund"

    print("Category filter validation: PASSED")

    # Test unsupported filter rejection

    try:

        resolve_filter(
            "Unknown Airline",
            AIRLINES
        )

    except ValueError:

        print("Invalid filter rejection: PASSED")

    else:

        raise AssertionError(
            "Invalid filter was accepted"
        )

    # Test retrieval before embedding generation

    result = retriever.retrieve(
        airline="Air India",
        category="baggage",
        top_k=5
    )

    assert result["status"] == "EMBEDDINGS_PENDING"

    print("Empty database handling: PASSED")

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    ))

    print("\nRetriever initialization successful!")
    print("Gemini API calls: 0")
    print("Actual semantic retrieval testing: PENDING")
