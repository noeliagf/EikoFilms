"""(Re-)embed every title whose text or model changed, e.g. after changing EMBEDDING_MODEL.

uv run python scripts/embed_titles.py
"""

import asyncio

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.embeddings import FastEmbedEmbedder
from app.services.embeddings import embed_all


async def main() -> None:
    settings = get_settings()
    embedder = FastEmbedEmbedder(settings.embedding_model, settings.embedding_cache_dir)
    async with SessionLocal() as session:
        count = await embed_all(session, embedder)
    print(f"Embedded {count} titles with {embedder.model_name}")


if __name__ == "__main__":
    asyncio.run(main())
