"""SerpApi Google Shopping adapter (https://serpapi.com/google-shopping-api).

Uses country/location parameters. Respects SerpApi's documented response
shapes; on any error the provider reports status='error' and never raises.
"""
from __future__ import annotations

import requests

from config.countries import CountryConfig
from config.settings import settings
from providers.base_provider import BaseProvider, Listing, ProviderResult
from utils.logger import get_logger

logger = get_logger("providers.serpapi")

SEARCH_ENDPOINT = "https://serpapi.com/search.json"


class SerpApiProvider(BaseProvider):
    name = "serpapi"
    is_demo = False
    min_request_interval = 1.0

    def is_configured(self) -> bool:
        return settings.has_serpapi

    def search(self, query: str, country: CountryConfig, page: int = 1) -> ProviderResult:
        if not self.is_configured():
            return ProviderResult(self.name, country.code, "skipped", [],
                                  detail="No SERPAPI_API_KEY configured.")
        params = {
            "engine": "google_shopping",
            "q": query,
            "api_key": settings.serpapi_api_key,
            "gl": country.serpapi_gl,
            "hl": "en",
            "num": 40,
        }
        if country.serpapi_location:
            params["location"] = country.serpapi_location
        if page > 1:
            params["start"] = (page - 1) * 40

        try:
            self._throttle()
            resp = requests.get(SEARCH_ENDPOINT, params=params,
                                timeout=settings.request_timeout_seconds)
            if resp.status_code == 401:
                return ProviderResult(self.name, country.code, "error", [],
                                      detail="SerpApi rejected the API key (401).")
            if resp.status_code == 429:
                return ProviderResult(self.name, country.code, "error", [],
                                      detail="SerpApi quota/rate limit reached (429).")
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            logger.warning("SerpApi request failed for %s: %s", country.code, type(exc).__name__)
            return ProviderResult(self.name, country.code, "error", [],
                                  detail=f"SerpApi request failed: {type(exc).__name__}")
        except ValueError:
            return ProviderResult(self.name, country.code, "error", [],
                                  detail="SerpApi returned non-JSON output.")

        if "error" in payload:
            return ProviderResult(self.name, country.code, "error", [],
                                  detail=f"SerpApi error: {payload['error'][:200]}")

        listings: list[Listing] = []
        for result in payload.get("shopping_results", []):
            price = result.get("extracted_price")
            title = result.get("title")
            if price is None or not title:
                continue
            listings.append(Listing(
                title=title,
                price=float(price),
                currency=result.get("currency") or country.currency,
                country=country.code,
                seller=result.get("source"),
                marketplace="Google Shopping",
                source_url=result.get("product_link") or result.get("link"),
                model=result.get("title"),
                condition="used" if "used" in title.lower() else "new",
                availability=None,
                shipping_cost=result.get("extracted_price") and None,
                rating=result.get("rating"),
                review_count=result.get("reviews"),
                image_url=result.get("thumbnail"),
                specs=None,
                is_demo=False,
                provider=self.name,
            ).sanitized())

        return ProviderResult(self.name, country.code, "ok", listings)
