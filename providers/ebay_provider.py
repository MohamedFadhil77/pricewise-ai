"""eBay Browse API adapter (developer.ebay.com, OAuth client-credentials).

Supports per-country eBay marketplace IDs via config/countries.py.
"""
from __future__ import annotations

import requests

from config.countries import CountryConfig
from config.settings import settings
from providers.base_provider import BaseProvider, Listing, ProviderResult
from utils.logger import get_logger

logger = get_logger("providers.ebay")

OAUTH_ENDPOINT = "https://api.ebay.com/identity/v1/oauth2/token"
BROWSE_ENDPOINT = "https://api.ebay.com/buy/browse/v1/item_summary/search"

_token_cache: dict[str, tuple[str, float]] = {}
_token_expiry_seconds = 3600 * 1.5


class EbayProvider(BaseProvider):
    name = "ebay"
    is_demo = False
    min_request_interval = 1.0

    def is_configured(self) -> bool:
        return settings.has_ebay

    def _get_token(self) -> str | None:
        import time
        cached = _token_cache.get("token")
        if cached and cached[1] > time.time():
            return cached[0]
        try:
            resp = requests.post(
                OAUTH_ENDPOINT,
                headers={"Content-Type": "application/x-www-form-urlencoded",
                         "Authorization": f"Basic {settings.ebay_cert_id}"},
                data={"grant_type": "client_credentials",
                      "scope": "https://api.ebay.com/oauth/api_scope"},
                timeout=settings.request_timeout_seconds,
            )
            resp.raise_for_status()
            token = resp.json().get("access_token")
        except (requests.RequestException, ValueError) as exc:
            logger.warning("eBay OAuth failed: %s", type(exc).__name__)
            return None
        if token:
            _token_cache["token"] = (token, time.time() + _token_expiry_seconds)
        return token

    def search(self, query: str, country: CountryConfig, page: int = 1) -> ProviderResult:
        if not self.is_configured():
            return ProviderResult(self.name, country.code, "skipped", [],
                                  detail="eBay credentials not configured.")
        token = self._get_token()
        if not token:
            return ProviderResult(self.name, country.code, "error", [],
                                  detail="eBay OAuth failed - check EBAY_APP_ID/EBAY_CERT_ID.")

        params = {"q": query, "limit": 40, "offset": (page - 1) * 40,
                  "X-EBAY-C-MARKETPLACE-ID": country.ebay_marketplace_id}
        try:
            self._throttle()
            resp = requests.get(BROWSE_ENDPOINT, params=params,
                                headers={"Authorization": f"Bearer {token}"},
                                timeout=settings.request_timeout_seconds)
            if resp.status_code == 429:
                return ProviderResult(self.name, country.code, "error", [],
                                      detail="eBay rate limit reached (429).")
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            logger.warning("eBay request failed for %s: %s", country.code, type(exc).__name__)
            return ProviderResult(self.name, country.code, "error", [],
                                  detail=f"eBay request failed: {type(exc).__name__}")
        except ValueError:
            return ProviderResult(self.name, country.code, "error", [],
                                  detail="eBay returned non-JSON output.")

        listings: list[Listing] = []
        for item in payload.get("itemSummaries", []):
            price_info = item.get("price") or {}
            value = price_info.get("value")
            currency = price_info.get("currency") or country.currency
            if value is None:
                continue
            try:
                price = float(value)
            except (TypeError, ValueError):
                continue
            shipping_info = item.get("shippingOptions") or [{}]
            shipping_cost = None
            for option in shipping_info:
                ship_cost = (option.get("shippingCost") or {}).get("value")
                if ship_cost is not None:
                    try:
                        shipping_cost = float(ship_cost)
                        break
                    except (TypeError, ValueError):
                        pass
            condition = item.get("condition") or "New"
            listings.append(Listing(
                title=item.get("title", ""),
                price=price,
                currency=currency,
                country=country.code,
                seller=item.get("seller", {}).get("username"),
                marketplace="eBay",
                source_url=item.get("itemWebUrl"),
                model=item.get("title"),
                condition=condition.lower() if condition.lower() in ("new", "used", "refurbished") else "new",
                availability=item.get("availability") or item.get("itemLocation", {}).get("country"),
                shipping_cost=shipping_cost,
                shipping_currency=currency,
                rating=None,
                review_count=None,
                image_url=item.get("image", {}).get("imageUrl"),
                specs=None,
                is_demo=False,
                provider=self.name,
            ).sanitized())

        return ProviderResult(self.name, country.code, "ok", listings)
