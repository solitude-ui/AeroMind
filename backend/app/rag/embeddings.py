# ============================================================
# AEROMIND - GEMINI EMBEDDINGS
# ============================================================

import os
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from dotenv import load_dotenv


# Load environment variables from the common project locations
PROJECT_ROOT = Path(__file__).resolve().parents[3]
for env_path in (
    PROJECT_ROOT / ".env",
    PROJECT_ROOT / "backend" / ".env",
    PROJECT_ROOT / "backend" / "app" / "api" / ".env",
):
    if env_path.exists():
        load_dotenv(env_path)


DEFAULT_MODEL = "gemini-embedding-001"
DEFAULT_DIMENSION = 768
BATCH_SIZE = 50

LOCAL_MODEL = "local-hashing-v1"
LOCAL_DIMENSION = 768


def _api_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()


class EmbeddingError(RuntimeError):
    pass


class GeminiEmbedder:
    """Create embeddings with the Gemini embedding model."""

    def __init__(self, model_name=None, dimension=None, api_key=None):
        self.model_name = (
            model_name
            or os.getenv("EMBEDDING_MODEL")
            or DEFAULT_MODEL
        )
        self.dimension = int(
            dimension
            or os.getenv("EMBEDDING_DIMENSION")
            or DEFAULT_DIMENSION
        )
        key = api_key or _api_key()
        if not key:
            raise EmbeddingError(
                "GEMINI_API_KEY or GOOGLE_API_KEY is missing from the environment."
            )
        from google import genai

        self.client = genai.Client(api_key=key)

    def _embed_batch(self, texts, task_type):
        from google.genai import types

        config = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=self.dimension,
        )
        last_error = None
        for attempt in range(4):
            try:
                response = self.client.models.embed_content(
                    model=self.model_name,
                    contents=texts,
                    config=config,
                )
                vectors = [
                    [float(value) for value in item.values]
                    for item in response.embeddings
                ]
                if len(vectors) != len(texts):
                    raise EmbeddingError(
                        "Embedding count does not match text count."
                    )
                return vectors
            except Exception as error:  # noqa: BLE001
                last_error = error
                message = str(error).lower()
                retryable = (
                    "429" in message
                    or "quota" in message
                    or "rate" in message
                    or "500" in message
                    or "503" in message
                    or "timeout" in message
                )
                if not retryable or attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
        raise EmbeddingError(str(last_error))

    def embed_documents(self, texts):
        vectors = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start:start + BATCH_SIZE]
            vectors.extend(
                self._embed_batch(batch, task_type="RETRIEVAL_DOCUMENT")
            )
        return vectors

    def embed_query(self, text):
        return self._embed_batch(
            [text], task_type="RETRIEVAL_QUERY"
        )[0]


class LocalEmbedder:
    """Offline embedder that hashes word and character n-grams."""

    def __init__(self, dimension=LOCAL_DIMENSION):
        from sklearn.feature_extraction.text import HashingVectorizer
        from sklearn.preprocessing import normalize

        self.model_name = LOCAL_MODEL
        self.dimension = int(dimension)
        self._normalize = normalize
        word_dims = self.dimension * 2 // 3
        self.word = HashingVectorizer(
            n_features=word_dims,
            analyzer="word",
            ngram_range=(1, 2),
            stop_words="english",
            alternate_sign=False,
            norm=None,
            lowercase=True,
        )
        self.char = HashingVectorizer(
            n_features=self.dimension - word_dims,
            analyzer="char_wb",
            ngram_range=(3, 5),
            alternate_sign=False,
            norm=None,
            lowercase=True,
        )

    def _embed_batch(self, texts):
        from scipy.sparse import hstack

        texts = [str(text or " ") for text in texts]
        matrix = hstack([
            self.word.transform(texts) * 1.0,
            self.char.transform(texts) * 0.5,
        ]).tocsr()
        matrix = self._normalize(matrix, norm="l2", axis=1)
        dense = matrix.toarray()
        vectors = []
        for row in dense:
            if not np.any(row):
                row = np.full(self.dimension, 1.0 / self.dimension)
            vectors.append([float(value) for value in row])
        return vectors

    def embed_documents(self, texts):
        vectors = []
        for start in range(0, len(texts), 200):
            vectors.extend(self._embed_batch(texts[start:start + 200]))
        return vectors

    def embed_query(self, text):
        return self._embed_batch([text])[0]


@lru_cache(maxsize=1)
def get_embedder():
    # Local embeddings are fast and need no API quota.
    # Set RAG_EMBEDDER=gemini to use the Gemini embedding model.
    if (os.getenv("RAG_EMBEDDER") or "local").strip().lower() == "gemini":
        return GeminiEmbedder()
    return LocalEmbedder()
