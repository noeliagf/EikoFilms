"""IGDB client for video games. Docs: https://api-docs.igdb.com/

IGDB authenticates through Twitch with the OAuth "client credentials" flow: the backend
trades its client id + secret for an app access token, valid for about two months.
"""

import re
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from app.catalog.base import CatalogError, CatalogItem
from app.models.enums import CatalogSource, TitleType

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
BASE_URL = "https://api.igdb.com/v4"
COVER_URL = "https://images.igdb.com/igdb/image/upload/t_cover_big/{image_id}.jpg"

_FIELDS = (
    "name, summary, first_release_date, genres.name, platforms.name, cover.image_id, "
    "game_modes.name, involved_companies.developer, involved_companies.company.name, "
    "total_rating, total_rating_count"
)

# IGDB game_types worth logging. Leaves out DLC (1), bundles (3), mods (5), episodes (6),
# seasons (7), forks (12), packs (13) and updates (14), which otherwise flood the results.
# Main game, expansion, standalone expansion, remake, remaster, expanded game, port:
_PLAYABLE_GAME_TYPES = (0, 2, 4, 8, 9, 10, 11)


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _escape(text: str) -> str:
    """IGDB queries use their own language (Apicalypse); escape quotes in user input."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


class IgdbProvider:
    source = CatalogSource.IGDB
    types = frozenset({TitleType.GAME})

    def __init__(self, http: httpx.AsyncClient, client_id: str, client_secret: str):
        self._http = http
        self._client_id = client_id
        self._client_secret = client_secret
        self._token: str | None = None
        self._token_expires_at = 0.0

    async def _access_token(self) -> str:
        if not (self._client_id and self._client_secret):
            raise CatalogError("IGDB_CLIENT_ID / IGDB_CLIENT_SECRET are not configured")
        if self._token and time.monotonic() < self._token_expires_at:
            return self._token
        try:
            response = await self._http.post(
                TOKEN_URL,
                params={
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "grant_type": "client_credentials",
                },
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise CatalogError(f"Twitch token request failed: {exc}") from exc
        data = response.json()
        self._token = data["access_token"]
        # Renew a minute early to avoid using a token right as it expires.
        self._token_expires_at = time.monotonic() + data["expires_in"] - 60
        return self._token

    async def _query(self, body: str) -> list[dict[str, Any]]:
        token = await self._access_token()
        try:
            response = await self._http.post(
                f"{BASE_URL}/games",
                content=body,
                headers={"Client-ID": self._client_id, "Authorization": f"Bearer {token}"},
            )
            if response.status_code == 401:  # token revoked: forget it so the next call renews
                self._token = None
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise CatalogError(f"IGDB request failed: {exc}") from exc
        return response.json()

    async def search(self, query: str, type: TitleType, limit: int = 10) -> list[CatalogItem]:
        # version_parent = null skips "Deluxe Edition"-style duplicates.
        game_types = ",".join(map(str, _PLAYABLE_GAME_TYPES))
        body = (
            f'search "{_escape(query)}"; fields {_FIELDS}; '
            f"where version_parent = null & game_type = ({game_types}); "
            f"limit {min(limit * 3, 50)};"
        )
        rows = await self._query(body)
        # IGDB's search ignores popularity: "zelda breath of the wild" ranks fan-made
        # entries above the real game. Re-rank: exact name match first, then the games
        # most people have rated. sorted() is stable, so ties keep IGDB's text relevance.
        wanted = _normalize(query)
        rows = sorted(
            rows,
            key=lambda r: (
                _normalize(r.get("name", "")) != wanted,
                -(r.get("total_rating_count") or 0),
            ),
        )
        return [self._parse(raw) for raw in rows[:limit]]

    async def popular(
        self, type: TitleType, page: int = 1, per_page: int = 50
    ) -> list[CatalogItem]:
        game_types = ",".join(map(str, _PLAYABLE_GAME_TYPES))
        rows = await self._query(
            f"fields {_FIELDS}; "
            f"where version_parent = null & game_type = ({game_types}) & total_rating_count > 0; "
            f"sort total_rating_count desc; limit {per_page}; offset {(page - 1) * per_page};"
        )
        return [self._parse(raw) for raw in rows]

    async def get_details(self, external_id: str, type: TitleType) -> CatalogItem:
        if not external_id.isdigit():
            raise CatalogError(f"Invalid IGDB id: {external_id}")
        rows = await self._query(f"fields {_FIELDS}; where id = {external_id};")
        if not rows:
            raise CatalogError(f"IGDB game {external_id} not found")
        return self._parse(rows[0])

    def _parse(self, raw: dict[str, Any]) -> CatalogItem:
        timestamp = raw.get("first_release_date")
        cover = raw.get("cover") or {}
        companies = raw.get("involved_companies", [])
        return CatalogItem(
            source=self.source,
            external_id=str(raw["id"]),
            type=TitleType.GAME,
            title=raw.get("name") or "Untitled",
            overview=raw.get("summary"),
            release_date=datetime.fromtimestamp(timestamp, UTC).date() if timestamp else None,
            genres=[g["name"] for g in raw.get("genres", [])],
            platforms=[p["name"] for p in raw.get("platforms", [])],
            creators=[c["company"]["name"] for c in companies if c.get("developer")],
            poster_url=COVER_URL.format(image_id=cover["image_id"]) if cover else None,
            details={"game_modes": [m["name"] for m in raw.get("game_modes", [])]},
            # IGDB rates 0-100; the app shows 0-10 everywhere.
            public_rating=round(raw["total_rating"] / 10, 1) if raw.get("total_rating") else None,
            rating_count=raw.get("total_rating_count"),
            complete=True,  # search already requests every field we store
        )
