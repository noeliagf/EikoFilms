"""Turn text into vectors whose distance reflects meaning ("embeddings").

The rest of the app only sees the Embedder protocol, so the model can be swapped (or faked
in tests) without touching the search code.
"""

from collections.abc import Sequence
from typing import Protocol

# Every model we use must produce vectors of this size: it's fixed in the database column.
EMBEDDING_DIM = 384


class Embedder(Protocol):
    model_name: str

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Vectors for the things being searched (title descriptions)."""
        ...

    async def embed_query(self, text: str) -> list[float]:
        """Vector for what the user typed. Some models encode queries differently."""
        ...
