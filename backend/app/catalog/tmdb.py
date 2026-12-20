"""TMDB client for movies and series. Docs: https://developer.themoviedb.org/reference"""

from typing import Any

import httpx

from app.catalog.base import CatalogError, CatalogItem, parse_date
from app.models.enums import CatalogSource, TitleType

BASE_URL = "https://api.themoviedb.org/3"
IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"

# Our type -> TMDB path segment.
_PATHS = {TitleType.MOVIE: "movie", TitleType.SERIES: "tv"}


class TmdbProvider:
    source = CatalogSource.TMDB
    types = frozenset(_PATHS)

    def __init__(self, http: httpx.AsyncClient, read_token: str, language: str = "en-US"):
        self._http = http
        self._token = read_token
        self._language = language
        # Search results only carry genre ids; the id -> name map rarely changes.
        self._genres: dict[TitleType, dict[int, str]] = {}

    async def _get(self, path: str, **params: Any) -> dict[str, Any]:
        if not self._token:
            raise CatalogError("TMDB_READ_TOKEN is not configured")
        try:
            response = await self._http.get(
                f"{BASE_URL}{path}",
                params={"language": self._language, **params},
                headers={"Authorization": f"Bearer {self._token}"},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise CatalogError(f"TMDB request failed: {exc}") from exc
        return response.json()

    async def _genre_names(self, type: TitleType) -> dict[int, str]:
        if type not in self._genres:
            data = await self._get(f"/genre/{_PATHS[type]}/list")
            self._genres[type] = {g["id"]: g["name"] for g in data.get("genres", [])}
        return self._genres[type]

    async def search(self, query: str, type: TitleType, limit: int = 10) -> list[CatalogItem]:
        data = await self._get(f"/search/{_PATHS[type]}", query=query, include_adult="false")
        return await self._parse_list(data.get("results", [])[:limit], type)

    async def popular(self, type: TitleType, page: int = 1) -> list[CatalogItem]:
        # Odd pages from "popular" (what people watch now), even ones from "top_rated"
        # (classics): a seed catalog with both recent and well-known titles.
        list_name = "popular" if page % 2 else "top_rated"
        data = await self._get(f"/{_PATHS[type]}/{list_name}", page=(page + 1) // 2)
        return await self._parse_list(data.get("results", []), type)

    async def _parse_list(
        self, results: list[dict[str, Any]], type: TitleType
    ) -> list[CatalogItem]:
        """List endpoints only carry genre ids: map them to names."""
        genre_names = await self._genre_names(type)
        items = []
        for raw in results:
            item = self._parse(raw, type)
            item.genres = [genre_names[g] for g in raw.get("genre_ids", []) if g in genre_names]
            items.append(item)
        return items

    async def get_details(self, external_id: str, type: TitleType) -> CatalogItem:
        raw = await self._get(f"/{_PATHS[type]}/{external_id}", append_to_response="credits")
        item = self._parse(raw, type)
        item.genres = [g["name"] for g in raw.get("genres", [])]
        item.complete = True
        if type is TitleType.MOVIE:
            item.runtime_minutes = raw.get("runtime") or None
            crew = raw.get("credits", {}).get("crew", [])
            item.creators = [p["name"] for p in crew if p.get("job") == "Director"]
        else:
            # episode_run_time is often empty for recent shows; fall back to the last episode.
            run_times = raw.get("episode_run_time") or []
            last_episode = raw.get("last_episode_to_air") or {}
            item.runtime_minutes = (run_times[0] if run_times else None) or last_episode.get(
                "runtime"
            )
            item.creators = [p["name"] for p in raw.get("created_by", [])]
            item.details = {
                "number_of_seasons": raw.get("number_of_seasons"),
                "number_of_episodes": raw.get("number_of_episodes"),
                "status": raw.get("status"),
            }
        return item

    def _parse(self, raw: dict[str, Any], type: TitleType) -> CatalogItem:
        # Movies use title/release_date; series use name/first_air_date.
        is_movie = type is TitleType.MOVIE
        poster = raw.get("poster_path")
        return CatalogItem(
            source=self.source,
            external_id=str(raw["id"]),
            type=type,
            title=raw.get("title" if is_movie else "name") or "Untitled",
            original_title=raw.get("original_title" if is_movie else "original_name"),
            overview=raw.get("overview") or None,
            release_date=parse_date(raw.get("release_date" if is_movie else "first_air_date")),
            poster_url=f"{IMAGE_BASE_URL}{poster}" if poster else None,
            # TMDB shows 0.0 for titles nobody voted on yet: that's "no rating", not zero.
            public_rating=round(raw["vote_average"], 1) if raw.get("vote_count") else None,
            rating_count=raw.get("vote_count"),
        )
