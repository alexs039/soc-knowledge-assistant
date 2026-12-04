"""Embedding backends. FastEmbed runs locally (ONNX, no GPU, no API key).
HashEmbedder is a deterministic offline fallback used by the tests."""

import hashlib
import math
import re
from typing import Protocol


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class FastEmbedEmbedder:
    def __init__(self, model_name: str, cache_dir: str | None = None):
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)
        self.dim = len(next(iter(self._model.embed(["probe"]))))

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.embed(texts)]


class HashEmbedder:
    """Bag-of-words hashed into a fixed-size vector. Not semantic, but good enough
    to check that keyword-matching documents are retrieved first."""

    def __init__(self, dim: int = 256):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vec = [0.0] * self.dim
            for token in re.findall(r"\w+", text.lower()):
                h = int(hashlib.md5(token.encode()).hexdigest(), 16)
                vec[h % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            vectors.append([x / norm for x in vec])
        return vectors


def build_embedder(provider: str, model_name: str, cache_dir: str | None = None) -> Embedder:
    if provider == "fastembed":
        return FastEmbedEmbedder(model_name, cache_dir)
    if provider == "hash":
        return HashEmbedder()
    raise ValueError(f"Unknown embedding provider: {provider}")
