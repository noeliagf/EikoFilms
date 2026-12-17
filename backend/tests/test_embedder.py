"""FastEmbedEmbedder without downloading a model: TextEmbedding is replaced by a stub."""

import numpy as np
import pytest

from app.embeddings import EMBEDDING_DIM, fastembed
from app.embeddings.fastembed import FastEmbedEmbedder


class StubModel:
    instances = 0

    def __init__(self, model_name: str, cache_dir: str | None = None, dim: int = EMBEDDING_DIM):
        StubModel.instances += 1
        self.dim = dim

    def query_embed(self, text):
        yield np.full(self.dim, 1.0)

    def passage_embed(self, texts):
        for i, _ in enumerate(texts):
            yield np.full(self.dim, float(i))


@pytest.fixture(autouse=True)
def stub(monkeypatch):
    StubModel.instances = 0
    monkeypatch.setattr(fastembed, "TextEmbedding", StubModel)


async def test_documents_and_queries_use_their_own_encoders():
    embedder = FastEmbedEmbedder("some-model")
    docs = await embedder.embed_documents(["a", "b"])
    query = await embedder.embed_query("q")

    assert [d[0] for d in docs] == [0.0, 1.0]  # passage_embed
    assert query[0] == 1.0  # query_embed
    assert len(query) == EMBEDDING_DIM
    assert isinstance(query[0], float)  # plain floats, not numpy: pgvector/JSON friendly


async def test_the_model_is_loaded_once_and_only_when_used():
    embedder = FastEmbedEmbedder("some-model")
    assert StubModel.instances == 0  # creating the API doesn't load anything
    await embedder.embed_query("a")
    await embedder.embed_documents(["b"])
    assert StubModel.instances == 1


async def test_a_model_with_the_wrong_size_is_rejected(monkeypatch):
    monkeypatch.setattr(fastembed, "TextEmbedding", lambda *a, **k: StubModel(*a, dim=768, **k))
    with pytest.raises(ValueError, match="768-d"):
        await FastEmbedEmbedder("big-model").embed_query("a")
