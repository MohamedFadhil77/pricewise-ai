"""Search Service: runs all configured providers for each target country,
deduplicates results, persists listings + per-provider source status.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed

from config.countries import CountryConfig
from database import repository
from providers.base_provider import BaseProvider, Listing, ProviderResult
from providers.demo_provider import DemoProvider
from providers.ebay_provider import EbayProvider
from providers.serpapi_provider import SerpApiProvider
from utils.logger import get_logger

logger = get_logger("services.search")

MAX_PROVIDERS_PARALLEL = 4


class ProviderRegistry:
    def __init__(self, include_demo: bool = True) -> None:
        self._providers: list[BaseProvider] = []
        if include_demo:
            self._providers.append(DemoProvider())
        self._providers.extend([SerpApiProvider(), EbayProvider()])

    def register(self, provider: BaseProvider) -> None:
        self._providers.append(provider)

    def active(self) -> list[BaseProvider]:
        return [p for p in self._providers if p.is_configured()]

    def all(self) -> list[BaseProvider]:
        return list(self._providers)

    def has_real_provider(self) -> bool:
        return any(p.is_configured() and not p.is_demo for p in self._providers)


def dedupe_listings(listings: list[Listing]) -> list[Listing]:
    """Drop duplicate listings keyed by (url, seller) then (title, price, seller)."""
    seen_keys: set[tuple] = set()
    unique: list[Listing] = []
    for listing in listings:
        key1 = (listing.source_url, listing.seller)
        key2 = (listing.title.lower(), round(listing.price, 2), listing.seller)
        if key1 in seen_keys or (listing.source_url and key2 in seen_keys):
            continue
        seen_keys.add(key1)
        if listing.source_url:
            seen_keys.add(key2)
        unique.append(listing)
    return unique


def _search_one(provider: BaseProvider, query: str, country: CountryConfig,
                pages: int) -> list[ProviderResult]:
    results: list[ProviderResult] = []
    for page in range(1, max(1, pages) + 1):
        try:
            result = provider.search(query, country, page)
        except Exception as exc:  # provider must not crash the pipeline
            logger.error("Provider %s crashed: %s", provider.name, type(exc).__name__)
            result = ProviderResult(provider.name, country.code, "error", [],
                                    detail=f"Unexpected error: {type(exc).__name__}")
        results.append(result)
        if result.status != "ok" or not result.listings:
            break
    return results


def run_search(task_id: int, query: str, countries: list[CountryConfig],
               pages_per_provider: int = 1,
               providers: list[BaseProvider] | None = None) -> tuple[list[Listing], list[dict]]:
    """Search all providers x countries. Returns (listings, source_status_rows)."""
    active = providers if providers is not None else ProviderRegistry().active()
    combos = [(p, c) for p in active for c in countries]
    source_rows: list[dict] = []
    all_listings: list[Listing] = []

    with ThreadPoolExecutor(max_workers=min(MAX_PROVIDERS_PARALLEL, len(combos) or 1)) as pool:
        futures = {pool.submit(_search_one, p, query, c, pages_per_provider): (p, c)
                   for p, c in combos}
        for future in as_completed(futures):
            provider, country = futures[future]
            for result in future.result():
                source_rows.append({
                    "provider": result.provider, "country": result.country,
                    "status": result.status,
                    "listing_count": len(result.listings),
                    "detail": result.detail,
                })
                all_listings.extend(result.listings)

    unique = dedupe_listings(all_listings)
    for row in source_rows:
        repository.record_source(task_id, row["provider"], row["country"],
                                 row["status"], row["listing_count"], row["detail"])
    for listing in unique:
        repository.save_listing(
            task_id=task_id,
            title=listing.title[:500],
            model=listing.model,
            seller=listing.seller,
            marketplace=listing.marketplace,
            country=listing.country,
            original_price=listing.price,
            currency=listing.currency,
            shipping_cost=listing.shipping_cost,
            shipping_currency=listing.shipping_currency,
            condition=listing.condition,
            availability=listing.availability,
            rating=listing.rating,
            review_count=listing.review_count,
            source_url=listing.source_url,
            provider=listing.provider,
            is_demo=listing.is_demo,
            specs_json=json.dumps(listing.specs) if listing.specs else None,
        )
    return unique, source_rows
