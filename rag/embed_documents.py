# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from agents.gemini_keys import active_api_key, call_with_fallback

load_dotenv()

_embeddings: GoogleGenerativeAIEmbeddings | None = None
_embeddings_key: str | None = None


def get_embedder() -> GoogleGenerativeAIEmbeddings:
    global _embeddings, _embeddings_key
    if _embeddings is None or _embeddings_key != active_api_key():
        _embeddings_key = active_api_key()
        _embeddings = GoogleGenerativeAIEmbeddings(
            model=f"models/{os.environ.get('EMBEDDING_MODEL', 'gemini-embedding-001')}",
            output_dimensionality=int(os.environ.get("EMBEDDING_DIM", "1536")),
            google_api_key=_embeddings_key,
        )
    return _embeddings


def embed_texts(texts: list[str]) -> list[list[float]]:
    return call_with_fallback(lambda: get_embedder().embed_documents(texts))


@lru_cache(maxsize=256)
def embed_query(text: str) -> list[float]:
    """Cached: monthly_optimization calls this once per spend category with the
    same identical query text, so caching avoids redundant embedding API calls."""
    return call_with_fallback(lambda: get_embedder().embed_query(text))
