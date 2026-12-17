# ============================================================
# AEROMIND - LOAD POLICY CHUNKS AND STORE EMBEDDINGS
# ============================================================

import json
import logging
from pathlib import Path

from .embeddings import get_embedder
from .vector_store import VectorStore


logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CHUNKS_FILE = PROJECT_ROOT / "backend" / "data" / "chunks" / "final_chunks.json"


def load_chunks():
    """Read the policy chunks and convert them to vector store records."""
    if not CHUNKS_FILE.exists():
        return []
    raw = json.loads(CHUNKS_FILE.read_text(encoding="utf-8-sig"))
    if isinstance(raw, dict):
        raw = raw.get("chunks", [])
    records = []
    for index, item in enumerate(raw):
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        metadata = dict(item.get("metadata") or {})
        for key, value in item.items():
            if key in ("text", "metadata", "chunk_id", "record_id"):
                continue
            metadata.setdefault(key, value)
        if not metadata.get("source_references"):
            reference = {
                key: item.get(key)
                for key in (
                    "filename",
                    "document_title",
                    "source_url",
                    "page_number",
                    "section_title",
                )
                if item.get(key) not in (None, "")
            }
            metadata["source_references"] = [reference] if reference else []
        metadata.setdefault("airline", item.get("airline"))
        metadata.setdefault("category", item.get("category"))
        metadata.setdefault("travel_scope", item.get("travel_scope") or "unspecified")
        metadata.setdefault("retrieval_layer", item.get("retrieval_layer") or "source_evidence")
        chunk_id = str(item.get("chunk_id") or f"chunk-{index}")
        record_id = str(item.get("record_id") or item.get("document_id") or chunk_id)
        records.append({
            "chunk_id": chunk_id,
            "record_id": record_id,
            "text": text,
            "metadata": metadata,
        })
    return records


def index_status():
    store = VectorStore()
    status = store.get_status()
    status["chunks_available"] = len(load_chunks())
    status["index_complete"] = (
        status["stored_vectors"] > 0
        and status["stored_vectors"] >= status["chunks_available"]
    )
    return status


def ensure_index(store=None, embedder=None, force=False):
    """Create embeddings for all policy chunks when the store is empty."""
    store = store or VectorStore()
    chunks = load_chunks()
    if not chunks:
        return store.get_status()

    embedder = embedder or get_embedder()
    status = store.get_status()
    metadata = store.collection.metadata or {}
    same_model = metadata.get("embedding_model") == embedder.model_name
    same_dimension = metadata.get("embedding_dimension") == embedder.dimension

    if (
        not force
        and status["stored_vectors"] >= len(chunks)
        and same_model
        and same_dimension
    ):
        return status

    logger.info("Embedding %s policy chunks with %s", len(chunks), embedder.model_name)
    if status["stored_vectors"] > 0 and not force and not same_model:
        raise ValueError(
            "Existing collection uses a different embedding model. "
            "Run ensure_index(force=True) after clearing the collection."
        )

    texts = [chunk["text"] for chunk in chunks]
    vectors = embedder.embed_documents(texts)
    store.add_embeddings(chunks, vectors, embedder.model_name)
    return store.get_status()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = ensure_index(force=True)
    print(json.dumps(result, indent=2))
