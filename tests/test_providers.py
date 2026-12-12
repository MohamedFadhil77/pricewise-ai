"""TEST 7 & 12: provider failure handling and demo mode without credentials."""
from config.countries import COUNTRIES
from providers.base_provider import BaseProvider, Listing, ProviderResult
from services.search_service import ProviderRegistry, dedupe_listings, run_search
from database import repository


class FailingProvider(BaseProvider):
    name = "failing"
    is_demo = False

    def is_configured(self):
        return True

    def search(self, query, country, page=1):
        raise ConnectionError("simulated outage")


class UnconfiguredProvider(FailingProvider):
    name = "unconfigured"

    def is_configured(self):
        return False

    def search(self, query, country, page=1):
        return ProviderResult(self.name, country.code, "skipped", [],
                              detail="Not configured.")


def test_unavailable_provider_does_not_crash_search():
    task_id = repository.create_task("req", "prod", "sum", "IN")
    listings, sources = run_search(
        task_id, "ThinkPad", [COUNTRIES["IN"]], pages_per_provider=1,
        providers=[FailingProvider(), ProviderRegistry().all()[0]])
    assert any(row["provider"] == "failing" and row["status"] == "error"
               for row in sources), "the failing provider must be reported"
    assert listings, "demo listings must still be collected despite the failure"


def test_unconfigured_provider_is_skipped():
    provider = UnconfiguredProvider()
    result = provider.search("x", COUNTRIES["IN"])
    assert result.status == "skipped"


def test_registry_reports_no_real_provider_without_keys():
    registry = ProviderRegistry(include_demo=True)
    assert registry.has_real_provider() is False
    demo = [p for p in registry.active() if p.is_demo]
    assert demo, "demo provider must always be available"


def test_demo_provider_marks_data_simulated():
    demo = ProviderRegistry().all()[0]
    result = demo.search("Lenovo ThinkPad", COUNTRIES["US"])
    assert result.status == "ok"
    assert result.listings
    assert all(listing.is_demo for listing in result.listings)


def test_search_survives_provider_exception_in_thread():
    task_id = repository.create_task("req", "prod", "sum", "US")
    class SlowCrash(FailingProvider):
        name = "slow_crash"
    listings, sources = run_search(task_id, "laptop", [COUNTRIES["US"]],
                                   providers=[SlowCrash()])
    assert all(isinstance(l, Listing) for l in listings)
