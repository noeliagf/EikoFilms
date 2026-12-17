"""Fill the local catalog with well-known titles, then embed them.

Search only ranks titles the catalog already holds, so a realistic catalog is needed to
try /titles/discover and to run the evaluation: popular and top-rated movies and series
from TMDB, the most-rated games from IGDB, plus every title the evaluation set expects.

    uv run python scripts/seed_catalog.py              # ~400 movies, ~400 series, ~400 games
    uv run python scripts/seed_catalog.py --pages 4    # smaller
"""

import argparse
import asyncio
import math

import httpx

from app.catalog.base import CatalogError
from app.catalog.registry import build_catalog
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.embeddings import FastEmbedEmbedder
from app.models import TitleType
from app.services.catalog import upsert_titles
from app.services.embeddings import embed_all
from scripts.search_eval_set import find_target, load_queries, normalize

TMDB_PAGE_SIZE, IGDB_PAGE_SIZE = 20, 50


async def main(pages: int) -> None:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=30) as http, SessionLocal() as session:
        catalog = build_catalog(http, settings)

        for type in TitleType:
            provider = catalog.provider_for(type)
            type_pages = (
                math.ceil(pages * TMDB_PAGE_SIZE / IGDB_PAGE_SIZE)
                if type is TitleType.GAME
                else pages
            )
            count = 0
            for page in range(1, type_pages + 1):
                count += len(await upsert_titles(session, await provider.popular(type, page)))
            print(f"{type.value:>6}: {count} popular titles")

        missing = []
        for query in load_queries():
            for target in query.expected:
                if await find_target(session, target):
                    continue
                # Not among the popular ones: look it up by name.
                try:
                    found = await catalog.provider_for(target.type).search(
                        target.title, target.type, 10
                    )
                except CatalogError as exc:
                    print(f"  ! {target.title}: {exc}")
                    found = []
                matches = [
                    i
                    for i in found
                    if normalize(i.title) == normalize(target.title)
                    and i.release_date
                    and abs(i.release_date.year - target.year) <= 1
                ]
                await upsert_titles(session, matches[:1])
                if not matches:
                    missing.append(target)
        for target in sorted(set(missing), key=lambda t: t.title):
            print(f"  ! evaluation target not found: {target}")

        print("Embedding (the model is downloaded on first use)...")
        embedder = FastEmbedEmbedder(settings.embedding_model, settings.embedding_cache_dir)
        print(f"Embedded {await embed_all(session, embedder)} titles with {embedder.model_name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pages", type=int, default=20, help="TMDB pages of 20 per type")
    asyncio.run(main(parser.parse_args().pages))
