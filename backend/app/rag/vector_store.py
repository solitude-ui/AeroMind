
# ============================================================
# AEROMIND - CHROMADB VECTOR STORE
# ============================================================

import json
import math
from pathlib import Path

import chromadb


# Configure database paths

PROJECT_ROOT = Path(__file__).resolve().parents[3]

CHROMA_PATH = PROJECT_ROOT / "backend" / "data" / "chroma_db"

COLLECTION_NAME = "aeromind_airline_policies_v1"


class VectorStore:

    def __init__(self):

        # Initialize persistent vector database

        CHROMA_PATH.mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=str(CHROMA_PATH)
        )

        # Create collection without automatic embeddings

        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=None,
            configuration={
                "hnsw": {
                    "space": "cosine"
                }
            },
            metadata={
                "dataset_status": "DEVELOPMENT_ONLY"
            }
        )

    @staticmethod
    def prepare_metadata(chunk):

        # Convert metadata into supported ChromaDB values

        metadata = dict(chunk["metadata"])

        metadata["chunk_id"] = chunk["chunk_id"]
        metadata["record_id"] = chunk["record_id"]

        cleaned = {}

        for key, value in metadata.items():

            if value is None:
                continue

            if isinstance(value, (str, int, float, bool)):
                cleaned[key] = value

            else:
                cleaned[key] = json.dumps(
                    value,
                    ensure_ascii=False
                )

        return cleaned

    def add_embeddings(self, chunks, embeddings, model_name):

        # Validate embedding count

        if not chunks or len(chunks) != len(embeddings):
            raise ValueError("Chunk and embedding count mismatch")

        if not model_name.strip():
            raise ValueError("Embedding model name is required")

        vectors = [
            [float(value) for value in vector]
            for vector in embeddings
        ]

        dimension = len(vectors[0])

        if dimension == 0:
            raise ValueError("Empty embedding vector")

        # Validate vector dimensions and values

        for vector in vectors:

            if len(vector) != dimension:
                raise ValueError("Inconsistent embedding dimensions")

            if not all(math.isfinite(v) for v in vector):
                raise ValueError("Invalid embedding values")

            if not any(vector):
                raise ValueError("Zero embedding vector")

        # Prevent mixing embedding models

        metadata = dict(self.collection.metadata or {})

        saved_model = metadata.get("embedding_model")
        saved_dimension = metadata.get("embedding_dimension")

        if self.collection.count() > 0 and not saved_model:
            raise ValueError("Existing collection model is unknown")

        if saved_model and saved_model != model_name:
            raise ValueError("Embedding model mismatch")

        if saved_dimension and saved_dimension != dimension:
            raise ValueError("Embedding dimension mismatch")

        metadata.update({
            "embedding_model": model_name,
            "embedding_dimension": dimension
        })

        self.collection.modify(metadata=metadata)

        # Store vectors, documents and metadata in batches

        batch_size = min(
            100,
            self.client.get_max_batch_size()
        )

        for start in range(0, len(chunks), batch_size):

            batch = chunks[start:start + batch_size]

            self.collection.upsert(
                ids=[c["chunk_id"] for c in batch],
                documents=[c["text"] for c in batch],
                embeddings=vectors[start:start + batch_size],
                metadatas=[
                    self.prepare_metadata(c)
                    for c in batch
                ]
            )

        return self.collection.count()

    def search(
        self,
        query_embedding,
        model_name,
        top_k=5,
        airline=None,
        category=None
    ):

        # Handle empty database

        if self.collection.count() == 0:

            return {
                "status": "EMBEDDINGS_PENDING",
                "results": []
            }

        metadata = self.collection.metadata or {}

        # Validate query embedding model and dimension

        if metadata.get("embedding_model") != model_name:
            raise ValueError("Query embedding model mismatch")

        query_embedding = [
            float(v) for v in query_embedding
        ]

        if len(query_embedding) != metadata.get(
            "embedding_dimension"
        ):
            raise ValueError("Query embedding dimension mismatch")

        if not all(math.isfinite(v) for v in query_embedding):
            raise ValueError("Invalid query embedding")

        if not any(query_embedding):
            raise ValueError("Zero query embedding")

        if top_k < 1:
            raise ValueError("top_k must be positive")

        # Build airline and category filters

        filters = []

        if airline:
            filters.append({
                "airline": {"$eq": airline}
            })

        if category:
            filters.append({
                "category": {"$eq": category}
            })

        arguments = {
            "query_embeddings": [query_embedding],
            "n_results": min(
                top_k,
                self.collection.count()
            ),
            "include": [
                "documents",
                "metadatas",
                "distances"
            ]
        }

        if len(filters) == 1:
            arguments["where"] = filters[0]

        elif len(filters) > 1:
            arguments["where"] = {"$and": filters}

        # Execute vector similarity search

        result = self.collection.query(**arguments)

        return {
            "status": "SUCCESS",
            "results": result
        }

    def get_status(self):

        # Return database status

        count = self.collection.count()

        return {
            "database_path": str(CHROMA_PATH),
            "collection_name": COLLECTION_NAME,
            "stored_vectors": count,
            "distance_metric": "cosine",
            "embedding_model": (
                self.collection.metadata or {}
            ).get("embedding_model"),
            "status": (
                "EMPTY_EMBEDDINGS_PENDING"
                if count == 0
                else "VECTORS_AVAILABLE"
            ),
            "gemini_api_calls": 0
        }


if __name__ == "__main__":

    store = VectorStore()

    print("=" * 60)
    print("AEROMIND CHROMADB INITIALIZATION")
    print("=" * 60)

    print(json.dumps(
        store.get_status(),
        indent=2
    ))

    print("\nChromaDB initialization successful!")
