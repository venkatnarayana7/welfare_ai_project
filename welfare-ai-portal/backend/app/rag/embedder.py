"""Embedding models behind one small interface (DRD s3: "multilingual embedding model/API",
"provider-agnostic" - the model can change without touching retrieval).

  sentence-transformers  the real model (default: intfloat/multilingual-e5-small, 384-d, English + Telugu)
  hash                   deterministic character-n-gram hashing; no download, used by tests and as an offline fallback.
                         It is lexical, not semantic - never use it for real answers.

Inference only: nothing here trains a model (training, if any, happens on Kaggle - see roadmap phases 6 and 8).
"""

import hashlib
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.config import get_settings


class Embedder(Protocol):
    name: str
    dim: int

    def embed_passages(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class HashEmbedder:
    """Hashes word unigrams/bigrams and character trigrams into `dim` buckets (signed), then L2-normalises."""

    name = "hash"

    def __init__(self, dim: int) -> None:
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        words = re.findall(r"\w+", text.lower())
        feats = list(words) + [f"{a} {b}" for a, b in zip(words, words[1:])]
        for w in words:
            padded = f"#{w}#"
            feats += [padded[i:i + 3] for i in range(max(len(padded) - 2, 1))]
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode("utf-8"), digest_size=8).digest(), "big")
            vec[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        return _normalize(vec)

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class SentenceTransformerEmbedder:
    """Wraps sentence-transformers. e5 models need the 'query: ' / 'passage: ' prefixes."""

    def __init__(self, model_name: str, dim: int) -> None:
        from sentence_transformers import SentenceTransformer  # heavy import: only when really used

        self.name = model_name
        # One shared cache (<repo>/storage/models) so the laptop CLI and the Docker backend use the same download.
        cache = Path(get_settings().storage_dir).resolve() / "models"
        cache.mkdir(parents=True, exist_ok=True)
        self._model = SentenceTransformer(model_name, device="cpu", cache_folder=str(cache))
        get_dim = getattr(self._model, "get_embedding_dimension", None) or self._model.get_sentence_embedding_dimension  # renamed in sentence-transformers 6
        actual = get_dim()
        if actual != dim:
            raise RuntimeError(f"{model_name} produces {actual}-d vectors but EMBEDDING_DIM is {dim}; "
                               "change EMBEDDING_DIM and add a migration that resizes the column.")
        self.dim = dim
        self._e5 = "e5" in model_name.lower()

    def _encode(self, texts: list[str], batch: int = 16) -> list[list[float]]:
        out = self._model.encode(texts, batch_size=batch, normalize_embeddings=True, show_progress_bar=False)
        return [list(map(float, row)) for row in out]

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return self._encode([f"passage: {t}" for t in texts] if self._e5 else texts)

    def embed_query(self, text: str) -> list[float]:
        return self._encode([f"query: {text}" if self._e5 else text], batch=1)[0]


@lru_cache
def get_embedder() -> Embedder:
    s = get_settings()
    if s.embedding_provider == "hash":
        return HashEmbedder(s.embedding_dim)
    return SentenceTransformerEmbedder(s.embedding_model, s.embedding_dim)
