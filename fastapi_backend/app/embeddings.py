"""OpenAI embeddings; importing this module never calls a provider."""
import math
from typing import Protocol

import httpx

from app.config import settings


class ProviderUnavailable(RuntimeError):
    pass


class EmbeddingProvider(Protocol):
    name: str
    model: str
    dimensions: int

    async def embed(self, texts: list[str], *, query: bool = False) -> list[list[float]]: ...


def embedding_ready() -> bool:
    return bool(settings.EMBEDDING_API_KEY or settings.GENERATION_API_KEY)


class OpenAIEmbeddings:
    name = "openai"

    def __init__(self):
        self.key = settings.EMBEDDING_API_KEY or settings.GENERATION_API_KEY
        if not self.key:
            raise ProviderUnavailable("Set EMBEDDING_API_KEY (or an OpenAI GENERATION_API_KEY) to enable semantic search. Text search remains available.")
        self.model = settings.EMBEDDING_MODEL
        self.dimensions = settings.EMBEDDING_DIMENSIONS

    async def embed(self, texts: list[str], *, query: bool = False) -> list[list[float]]:
        # OpenAI embeds raw text for both retrieval roles; no provider-specific task prefixes.
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=60, follow_redirects=False) as client:
            response = await client.post("https://api.openai.com/v1/embeddings", headers={"Authorization": f"Bearer {self.key}"}, json={"model": self.model, "input": texts, "dimensions": self.dimensions, "encoding_format": "float"})
        if response.status_code in {401, 403}:
            raise ProviderUnavailable("OpenAI rejected the embedding credentials. Check EMBEDDING_API_KEY and model access.")
        if response.status_code == 429:
            raise ProviderUnavailable("OpenAI embedding quota or rate limit reached. Check billing, then retry.")
        if not response.is_success:
            raise ProviderUnavailable("OpenAI embeddings are temporarily unavailable; retry later.")
        items = response.json().get("data", [])
        if len(items) != len(texts) or sorted(item.get("index", -1) for item in items) != list(range(len(texts))):
            raise RuntimeError("Embedding provider returned an unexpected item count or index")
        vectors = [item.get("embedding") for item in sorted(items, key=lambda item: item["index"])]
        normalized = []
        for vector in vectors:
            if not isinstance(vector, list) or len(vector) != self.dimensions:
                raise RuntimeError("Embedding provider returned an unexpected dimension")
            if not all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) for value in vector):
                raise RuntimeError("Embedding provider returned invalid values")
            norm = math.sqrt(sum(value * value for value in vector))
            if not norm or not math.isfinite(norm):
                raise RuntimeError("Embedding provider returned an invalid vector norm")
            normalized.append([value / norm for value in vector])
        return normalized


def get_embedding_provider() -> EmbeddingProvider:
    return OpenAIEmbeddings()


def chunk_text(text: str, size: int = 1200) -> list[dict]:
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + size // 2, end)
            if boundary > start:
                end = boundary
        passage = text[start:end]
        if passage.strip():
            chunks.append({"content": passage, "start": start, "end": end})
        start = end
    return chunks
