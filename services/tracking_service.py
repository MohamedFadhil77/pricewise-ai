"""Tracking Service: record price points and re-check tracked products."""
from __future__ import annotations

from datetime import datetime, timezone

from database import repository
from providers.base_provider import Listing
from providers.currency_provider import CurrencyProvider
from utils.logger import get_logger

logger = get_logger("services.tracking")


def track_from_listing(tracked_id: int, listing: Listing) -> float | None:
    """Append a price-history point from a fresh listing fetch."""
    currency_provider = CurrencyProvider()
    try:
        inr_price, _ = currency_provider.convert_to_inr(listing.price, listing.currency)
    except Exception:
        inr_price = None
    point = repository.add_price_point(
        tracked_id=tracked_id, price=listing.price, currency=listing.currency,
        inr_price=inr_price, source_url=listing.source_url,
        provider=listing.provider, is_demo=listing.is_demo,
    )
    return inr_price


def record_manual_price(tracked_id: int, price: float, currency: str,
                        source_url: str | None = None, is_demo: bool = False) -> float | None:
    currency_provider = CurrencyProvider()
    try:
        inr_price, _ = currency_provider.convert_to_inr(price, currency)
    except Exception:
        inr_price = None
    repository.add_price_point(tracked_id, price, currency, inr_price,
                               source_url, "manual", is_demo)
    return inr_price


def due_for_check(tracked, interval_minutes: int | None = None) -> bool:
    if not tracked.active:
        return False
    if tracked.last_checked_at is None:
        return True
    interval = tracked.check_interval_minutes if interval_minutes is None else interval_minutes
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    elapsed = now - tracked.last_checked_at
    return elapsed.total_seconds() >= interval * 60


def run_tracking_cycle(tracked_list=None) -> list[dict]:
    """Re-check every due tracked product using demo data or the live provider.

    Returns a summary list: [{tracked_id, title, new_price, previous_price, changed}]
    """
    from services.search_service import ProviderRegistry
    currency_provider = CurrencyProvider()
    summary: list[dict] = []

    items = tracked_list if tracked_list is not None else repository.list_tracked_products(active_only=True)
    registry = ProviderRegistry(include_demo=True)
    active = registry.active()

    for tracked in items:
        if not due_for_check(tracked):
            continue
        query = " ".join(t for t in [tracked.brand, tracked.model, tracked.title] if t)
        listing = _find_listing(active, query, tracked)
        if listing is None:
            summary.append({"tracked_id": tracked.id, "title": tracked.title,
                            "status": "no_result"})
            continue
        try:
            inr_price, _ = currency_provider.convert_to_inr(listing.price, listing.currency)
        except Exception:
            inr_price = None
        previous = tracked.last_price
        repository.add_price_point(
            tracked.id, listing.price, listing.currency, inr_price,
            listing.source_url, listing.provider, listing.is_demo,
        )
        from services.alert_service import evaluate_alerts
        evaluate_alerts(tracked.id, listing.price, listing.currency, inr_price)
        summary.append({
            "tracked_id": tracked.id, "title": tracked.title, "status": "checked",
            "new_price": listing.price, "currency": listing.currency,
            "inr_price": inr_price, "previous_price": previous,
            "changed": previous is not None and previous != listing.price,
            "is_demo": listing.is_demo,
        })
    return summary


def _find_listing(active_providers, query: str, tracked) -> Listing | None:
    from config.countries import COUNTRIES, get_country
    country = get_country(tracked.country or "IN") or COUNTRIES["IN"]
    for provider in active_providers:
        try:
            result = provider.search(query, country, 1)
        except Exception:
            continue
        if result.status == "ok" and result.listings:
            best = min(result.listings, key=lambda l: l.price)
            best.provider = provider.name
            return best
    return None
