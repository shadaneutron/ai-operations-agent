"""Embedding providers.

The default hashing provider is a lightweight lexical-semantic baseline: it
needs no download or API key, but it does not understand paraphrases like a
multilingual transformer does. The optional sentence-transformers provider
implements the same interface for real semantic embeddings.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Protocol

from app.config import get_settings
from app.services.text import expand_synonyms, tokenize

DIMENSIONS = 192


class EmbeddingProvider(Protocol):
    name: str

    def embed(self, text: str) -> list[float]: ...

    def embed_many(self, texts: list[str]) -> list[list[float]]: ...


@dataclass
class HashingEmbedder:
    dimensions: int = DIMENSIONS
    name: str = "hashing-local"

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = expand_synonyms(tokenize(text))
        features = list(tokens)
        # Character trigrams give the baseline some tolerance for Arabic
        # morphology and spelling variation.
        for token in tokens:
            if len(token) > 5:
                features.extend(token[index : index + 3] for index in range(len(token) - 2))
        for feature in features:
            digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "little") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[bucket] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [round(value / norm, 6) for value in vector]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(text) for text in texts]


class SentenceTransformerEmbedder:
    """Optional provider; imports and downloads only when explicitly enabled."""

    def __init__(self, model_name: str) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "Install backend/requirements-embeddings.txt to use sentence-transformers embeddings"
            ) from exc
        self.name = f"sentence-transformers:{model_name}"
        self._model = SentenceTransformer(model_name)

    def embed(self, text: str) -> list[float]:
        return self.embed_many([text])[0]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [[round(float(value), 6) for value in vector] for vector in vectors]


_provider: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    global _provider
    if _provider is not None:
        return _provider
    settings = get_settings()
    if settings.embedding_provider == "sentence-transformers":
        _provider = SentenceTransformerEmbedder(settings.embedding_model)
    else:
        _provider = HashingEmbedder()
    return _provider


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True))
