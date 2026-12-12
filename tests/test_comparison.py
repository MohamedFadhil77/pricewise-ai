"""TEST 3, 4 & 8: comparison - multi-currency conversion and multi-country search."""
from services.comparison_service import cheapest_view, enrich_listings
from services.search_service import ProviderRegistry, dedupe_listings


def test_search_across_multiple_countries():
    from config.countries import resolve_countries
    task_id = _create_task()
    listings, sources = _run_search(task_id, resolve_countries(["IN", "US"]))
    assert listings, "demo search should return listings"
    countries = {listing.country for listing in listings}
    assert {"IN", "US"} <= countries
    assert all(row["status"] in ("ok", "error", "skipped") for row in sources)


def test_currency_conversion_in_comparison():
    from config.countries import resolve_countries
    task_id = _create_task()
    _run_search(task_id, resolve_countries(["IN", "US", "GB"]))
    views = enrich_listings(task_id)
    priced = [v for v in views if v.inr_price is not None]
    assert priced, "all listings should convert to INR"
    usd = [v for v in priced if v.currency == "USD"]
    if usd:
        # USD prices must not equal their original numeric value in INR
        assert any(v.inr_price != v.original_price for v in usd)


def test_cheapest_selection():
    from config.countries import resolve_countries
    task_id = _create_task()
    _run_search(task_id, resolve_countries(["IN"]))
    views = enrich_listings(task_id)
    cheapest = cheapest_view(views)
    assert cheapest is not None
    assert cheapest.inr_price == min(v.inr_price for v in views if v.inr_price is not None)


def test_dedupe_removes_duplicates():
    from providers.base_provider import Listing
    listing = Listing(title="X", price=100, currency="INR",
                      source_url="https://example.com/x", seller="S")
    duplicate = Listing(title="X", price=100, currency="INR",
                        source_url="https://example.com/x", seller="S")
    assert len(dedupe_listings([listing, duplicate])) == 1


def _create_task():
    from database import repository
    return repository.create_task("test request", "test", "summary", "IN")


def _run_search(task_id, countries):
    from services.search_service import run_search
    providers = ProviderRegistry(include_demo=True).active()
    return run_search(task_id, "Lenovo ThinkPad", countries, pages_per_provider=1,
                      providers=providers)
