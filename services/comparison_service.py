"""Comparison Service: currency conversion, matching, cheapest computation."""
from __future__ import annotations

from dataclasses import dataclass, field

from agent.product_matcher import (
    MATCH_EXACT, MATCH_SIMILAR, compare_listings,
)
from config.settings import settings
from database import repository
from providers.currency_provider import CurrencyProvider
from utils.logger import get_logger

logger = get_logger("services.comparison")


@dataclass
class ComparableView:
    """A DB listing enriched with converted price, specs and match info."""
    listing_id: int
    title: str
    model: str | None
    seller: str | None
    marketplace: str | None
    country: str | None
    original_price: float
    currency: str
    inr_price: float | None
    rate_source: str | None = None
    rate_is_estimate: bool = False
    shipping_cost: float | None = None
    condition: str = "new"
    availability: str | None = None
    rating: float | None = None
    source_url: str | None = None
    provider: str | None = None
    is_demo: bool = False
    specs: dict | None = None
    match_class: str | None = None
    match_confidence: float | None = None
    landed_cost_inr: float | None = None
    landed_components: dict = field(default_factory=dict)


def enrich_listings(task_id: int, reference_specs: dict | None = None) -> list[ComparableView]:
    """Load a task's listings, convert prices to INR and classify matches."""
    currency_provider = CurrencyProvider()
    views: list[ComparableView] = []

    for listing in repository.get_listings_for_task(task_id):
        try:
            inr_price, rate_info = currency_provider.convert_to_inr(
                listing.original_price, listing.currency)
        except Exception as exc:
            logger.warning("Currency conversion failed for listing %s: %s",
                           listing.id, type(exc).__name__)
            inr_price, rate_info = None, None

        import json
        specs = json.loads(listing.specs_json) if listing.specs_json else None
        if specs is None:
            from agent.specification_agent import extract_specs
            specs = extract_specs(listing.title, category="laptop")

        verdict = None
        if reference_specs is not None:
            verdict = compare_listings(reference_specs, specs, listing.title, listing.title)

        view = ComparableView(
            listing_id=listing.id, title=listing.title, model=listing.model,
            seller=listing.seller, marketplace=listing.marketplace,
            country=listing.country, original_price=listing.original_price,
            currency=listing.currency, inr_price=inr_price,
            rate_source=rate_info.source if rate_info else None,
            rate_is_estimate=rate_info.is_estimate if rate_info else False,
            shipping_cost=listing.shipping_cost, condition=listing.condition,
            availability=listing.availability, rating=listing.rating,
            source_url=listing.source_url, provider=listing.provider,
            is_demo=listing.is_demo, specs=specs,
            match_class=verdict.match_class if verdict else listing.match_class,
            match_confidence=verdict.confidence if verdict else listing.match_confidence,
        )
        views.append(view)
        repository.upsert_product_listing(listing, specs)

    _classify_against_best_match(views, reference_specs)
    return views


def _classify_against_best_match(views: list[ComparableView],
                                 reference_specs: dict | None) -> None:
    """Re-classify each listing against the reference (requested) configuration."""
    if reference_specs is None:
        return
    for view in views:
        verdict = compare_listings(reference_specs, view.specs, "requested", view.title)
        view.match_class = verdict.match_class
        view.match_confidence = verdict.confidence


def cheapest_view(views: list[ComparableView]) -> ComparableView | None:
    priced = [v for v in views if v.inr_price is not None]
    return min(priced, key=lambda v: v.inr_price) if priced else None


def cheapest_exact(views: list[ComparableView]) -> ComparableView | None:
    exact = [v for v in views if v.match_class == MATCH_EXACT and v.inr_price is not None]
    if not exact:
        exact = [v for v in views if v.match_class == MATCH_SIMILAR and v.inr_price is not None]
    return min(exact, key=lambda v: v.inr_price) if exact else None


def best_value(views: list[ComparableView]) -> ComparableView | None:
    """Cheapest INR price among listings with complete critical specs."""
    from agent.specification_agent import missing_critical_specs
    complete = [v for v in views
                if v.inr_price is not None and not missing_critical_specs(v.specs)]
    if not complete:
        complete = [v for v in views if v.inr_price is not None]
    return min(complete, key=lambda v: v.inr_price) if complete else None


def best_domestic(views: list[ComparableView], home_country: str = "IN") -> ComparableView | None:
    domestic = [v for v in views
                if v.country == home_country and v.inr_price is not None
                and (v.condition or "new") == "new"]
    return min(domestic, key=lambda v: v.inr_price) if domestic else None


def best_international(views: list[ComparableView], home_country: str = "IN") -> ComparableView | None:
    intl = [v for v in views
            if v.country and v.country != home_country and v.landed_cost_inr is not None]
    return min(intl, key=lambda v: v.landed_cost_inr) if intl else None
