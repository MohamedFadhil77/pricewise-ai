"""Data-access helpers shared by services and the UI."""
from __future__ import annotations

import json

from sqlalchemy import delete, select

from database.db import get_session
from database.models import (
    ApplicationSetting, PriceAlert, PriceHistory, Product, ProductListing,
    ProductVariant, ResearchTask, SearchSource, TrackedProduct,
)
from utils.helpers import stable_hash


# --- Research tasks -------------------------------------------------------

def create_task(original_request: str, parsed_product: str | None,
                parsed_summary: str | None, countries: str | None) -> int:
    with get_session() as session:
        task = ResearchTask(original_request=original_request, parsed_product=parsed_product,
                            parsed_summary=parsed_summary, countries=countries, status="running")
        session.add(task)
        session.flush()
        return task.id


def complete_task(task_id: int, listing_count: int, status: str = "completed") -> None:
    with get_session() as session:
        task = session.get(ResearchTask, task_id)
        if task:
            task.status = status
            task.listing_count = listing_count


def get_task(task_id: int) -> ResearchTask | None:
    with get_session() as session:
        return session.get(ResearchTask, task_id)


def list_tasks(limit: int = 50) -> list[ResearchTask]:
    with get_session() as session:
        return list(session.execute(
            select(ResearchTask).order_by(ResearchTask.created_at.desc()).limit(limit)
        ).scalars())


def delete_task(task_id: int) -> None:
    with get_session() as session:
        session.execute(delete(ProductListing).where(ProductListing.task_id == task_id))
        session.execute(delete(SearchSource).where(SearchSource.task_id == task_id))
        session.execute(delete(ResearchTask).where(ResearchTask.id == task_id))


# --- Listings -------------------------------------------------------------

def save_listing(task_id: int, **fields) -> ProductListing | None:
    """Insert a listing; duplicate (task, url, seller) rows are ignored."""
    with get_session() as session:
        url = fields.get("source_url")
        seller = fields.get("seller") or ""
        if url:
            existing = session.execute(
                select(ProductListing).where(
                    ProductListing.task_id == task_id,
                    ProductListing.source_url == url,
                    ProductListing.seller == seller,
                )
            ).scalar_one_or_none()
            if existing:
                return None
        listing = ProductListing(task_id=task_id, **fields)
        session.add(listing)
        session.flush()
        return listing


def upsert_product_listing(listing: ProductListing, specs: dict | None) -> ProductListing:
    """Attach a Product/Variant identity to a detached listing row."""
    with get_session() as session:
        db_listing = session.get(ProductListing, listing.id)
        if not db_listing:
            return listing
        if specs is not None:
            db_listing.specs_json = json.dumps(specs)
        if listing.product_id:
            db_listing.product_id = listing.product_id
        if listing.variant_id:
            db_listing.variant_id = listing.variant_id
        if listing.match_class:
            db_listing.match_class = listing.match_class
            db_listing.match_confidence = listing.match_confidence
        session.flush()
        session.refresh(db_listing)
        return db_listing


def get_listings_for_task(task_id: int) -> list[ProductListing]:
    with get_session() as session:
        return list(session.execute(
            select(ProductListing).where(ProductListing.task_id == task_id)
            .order_by(ProductListing.inr_price.asc().nulls_last(), ProductListing.id)
        ).scalars())


def get_listing(listing_id: int) -> ProductListing | None:
    with get_session() as session:
        return session.get(ProductListing, listing_id)


# --- Search sources -------------------------------------------------------

def record_source(task_id: int, provider: str, country: str | None,
                  status: str, listing_count: int, detail: str | None = None) -> None:
    with get_session() as session:
        session.add(SearchSource(task_id=task_id, provider=provider, country=country,
                                 status=status, listing_count=listing_count, detail=detail))


def get_sources_for_task(task_id: int) -> list[SearchSource]:
    with get_session() as session:
        return list(session.execute(
            select(SearchSource).where(SearchSource.task_id == task_id)
            .order_by(SearchSource.searched_at)
        ).scalars())


# --- Products / variants --------------------------------------------------

def upsert_product(brand: str, family: str | None, model: str | None,
                   category: str = "laptop", image_url: str | None = None) -> Product:
    with get_session() as session:
        existing = session.execute(
            select(Product).where(
                Product.brand == (brand or "").lower(),
                Product.family == (family or None),
                Product.model == (model or None),
            )
        ).scalar_one_or_none()
        if existing:
            return existing
        product = Product(brand=(brand or "").lower(), family=family, model=model,
                          category=category, image_url=image_url)
        session.add(product)
        session.flush()
        return product


def upsert_variant(product_id: int, specs: dict) -> ProductVariant:
    config_hash = stable_hash(json.dumps(specs, sort_keys=True, default=str))
    with get_session() as session:
        existing = session.execute(
            select(ProductVariant).where(
                ProductVariant.product_id == product_id,
                ProductVariant.config_hash == config_hash,
            )
        ).scalar_one_or_none()
        if existing:
            return existing
        variant = ProductVariant(product_id=product_id, config_hash=config_hash,
                                 specs_json=json.dumps(specs, default=str))
        session.add(variant)
        session.flush()
        return variant


# --- Tracking -------------------------------------------------------------

def add_tracked_product(**fields) -> TrackedProduct:
    with get_session() as session:
        tracked = TrackedProduct(**fields)
        session.add(tracked)
        session.flush()
        return tracked


def list_tracked_products(active_only: bool = False) -> list[TrackedProduct]:
    with get_session() as session:
        query = select(TrackedProduct).order_by(TrackedProduct.created_at.desc())
        if active_only:
            query = query.where(TrackedProduct.active)
        return list(session.execute(query).scalars())


def get_tracked(tracked_id: int) -> TrackedProduct | None:
    with get_session() as session:
        return session.get(TrackedProduct, tracked_id)


def remove_tracked_product(tracked_id: int) -> bool:
    with get_session() as session:
        tracked = session.get(TrackedProduct, tracked_id)
        if not tracked:
            return False
        session.execute(delete(PriceAlert).where(PriceAlert.tracked_product_id == tracked_id))
        session.execute(delete(PriceHistory).where(PriceHistory.tracked_product_id == tracked_id))
        session.delete(tracked)
        return True


def set_tracked_target(tracked_id: int, target_price: float, target_currency: str) -> bool:
    with get_session() as session:
        tracked = session.get(TrackedProduct, tracked_id)
        if not tracked:
            return False
        tracked.target_price = target_price
        tracked.target_currency = target_currency
        return True


# --- Price history --------------------------------------------------------

def add_price_point(tracked_id: int, price: float, currency: str, inr_price: float | None,
                    source_url: str | None, provider: str | None, is_demo: bool) -> PriceHistory:
    with get_session() as session:
        point = PriceHistory(
            tracked_product_id=tracked_id, price=price, currency=currency,
            inr_price=inr_price, source_url=source_url, provider=provider, is_demo=is_demo,
        )
        session.add(point)
        tracked = session.get(TrackedProduct, tracked_id)
        if tracked:
            tracked.last_price = price
            tracked.last_checked_at = point.checked_at
        session.flush()
        return point


def get_history(tracked_id: int) -> list[PriceHistory]:
    with get_session() as session:
        return list(session.execute(
            select(PriceHistory).where(PriceHistory.tracked_product_id == tracked_id)
            .order_by(PriceHistory.checked_at)
        ).scalars())


# --- Alerts ---------------------------------------------------------------

def add_alert(tracked_id: int, trigger_price: float, currency: str, inr_price: float | None,
              target_price: float, target_currency: str, message: str) -> PriceAlert:
    with get_session() as session:
        alert = PriceAlert(
            tracked_product_id=tracked_id, trigger_price=trigger_price, currency=currency,
            inr_price=inr_price, target_price=target_price, target_currency=target_currency,
            message=message,
        )
        session.add(alert)
        session.flush()
        return alert


def list_alerts(only_unseen: bool = False, limit: int = 50) -> list[PriceAlert]:
    with get_session() as session:
        query = select(PriceAlert).order_by(PriceAlert.triggered_at.desc()).limit(limit)
        if only_unseen:
            query = query.where(PriceAlert.seen.is_(False))
        return list(session.execute(query).scalars())


def mark_alerts_seen() -> None:
    with get_session() as session:
        for alert in session.execute(select(PriceAlert).where(PriceAlert.seen.is_(False))).scalars():
            alert.seen = True


# --- Application settings -------------------------------------------------

def get_setting(key: str, default: str | None = None) -> str | None:
    with get_session() as session:
        row = session.get(ApplicationSetting, key)
        return row.value if row and row.value is not None else default


def set_setting(key: str, value: str | None) -> None:
    with get_session() as session:
        row = session.get(ApplicationSetting, key)
        if row:
            row.value = value
        else:
            session.add(ApplicationSetting(key=key, value=value))


def all_settings() -> dict[str, str]:
    with get_session() as session:
        rows = session.execute(select(ApplicationSetting)).scalars()
        return {row.key: row.value or "" for row in rows}
