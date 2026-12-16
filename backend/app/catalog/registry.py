import httpx

from app.catalog.base import CatalogError, CatalogProvider
from app.catalog.igdb import IgdbProvider
from app.catalog.tmdb import TmdbProvider
from app.core.config import Settings
from app.models.enums import TitleType


class Catalog:
    """Routes each title type to the provider that knows about it."""

    def __init__(self, providers: list[CatalogProvider]):
        self._by_type: dict[TitleType, CatalogProvider] = {}
        for provider in providers:
            for type in provider.types:
                self._by_type[type] = provider

    def provider_for(self, type: TitleType) -> CatalogProvider:
        try:
            return self._by_type[type]
        except KeyError:
            raise CatalogError(f"No catalog provider for {type}") from None


def build_catalog(http: httpx.AsyncClient, settings: Settings) -> Catalog:
    return Catalog(
        [
            TmdbProvider(http, settings.tmdb_read_token),
            IgdbProvider(http, settings.igdb_client_id, settings.igdb_client_secret),
        ]
    )
