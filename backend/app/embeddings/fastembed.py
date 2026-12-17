"""Local embedding model through fastembed (ONNX Runtime, CPU, no PyTorch)."""

import asyncio
import threading
from collections.abc import Sequence

from fastembed import TextEmbedding

from app.embeddings.base import EMBEDDING_DIM


class FastEmbedEmbedder:
    def __init__(self, model_name: str, cache_dir: str | None = None):
        self.model_name = model_name
        self._cache_dir = cache_dir
        self._model: TextEmbedding | None = None
        self._lock = threading.Lock()

    def _load(self) -> TextEmbedding:
        # Loaded on first use, not at startup: the API starts instantly and the
        # model (downloaded once) is only read into memory when someone searches.
        with self._lock:
            if self._model is None:
                model = TextEmbedding(self.model_name, cache_dir=self._cache_dir)
                dim = len(next(iter(model.query_embed("dimension check"))))
                if dim != EMBEDDING_DIM:
                    raise ValueError(
                        f"{self.model_name} produces {dim}-d vectors; the database expects "
                        f"{EMBEDDING_DIM}"
                    )
                self._model = model
            return self._model

    def _embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [v.tolist() for v in self._load().passage_embed(list(texts))]

    def _embed_query(self, text: str) -> list[float]:
        return next(iter(self._load().query_embed(text))).tolist()

    # The model is CPU-bound: run it in a worker thread so it never blocks the event loop.
    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return await asyncio.to_thread(self._embed_documents, texts)

    async def embed_query(self, text: str) -> list[float]:
        return await asyncio.to_thread(self._embed_query, text)
