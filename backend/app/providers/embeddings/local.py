from __future__ import annotations

import threading
from functools import lru_cache
from typing import Any

import numpy as np
import numpy.typing as npt

from app.services.models.catalog import get_spec

MODEL_ID = "multilingual-minilm"


class EmbeddingUnavailableError(RuntimeError):
    pass


class LocalEmbedder:
    """Sentence-transformers model loaded strictly from the locally installed copy."""

    def __init__(self) -> None:
        spec = get_spec(MODEL_ID)
        assert spec is not None
        self.spec = spec
        self._model: Any = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self.spec.is_installed()

    def _load(self) -> Any:
        if not self.available:
            raise EmbeddingUnavailableError(
                "Install the Multilingual MiniLM model in the Model Manager"
            )
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(
                    str(self.spec.local_dir), device="cpu", local_files_only=True
                )
            return self._model

    def similarity(self, left: list[str], right: list[str]) -> npt.NDArray[np.float64]:
        """Cosine similarity matrix (len(left) x len(right)) of normalized embeddings."""
        model = self._load()
        a = model.encode(left, normalize_embeddings=True, convert_to_numpy=True)
        b = model.encode(right, normalize_embeddings=True, convert_to_numpy=True)
        return np.asarray(a @ b.T, dtype=np.float64)


@lru_cache
def get_embedder() -> LocalEmbedder:
    return LocalEmbedder()
