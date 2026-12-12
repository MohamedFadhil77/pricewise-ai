"""TEST 9, 11 & 12: database persistence, report reopening, demo mode."""
import json

from database import repository


def test_task_and_listings_persist():
    task_id = repository.create_task("Find a ThinkPad", "Lenovo ThinkPad", "summary", "IN, US")
    repository.save_listing(
        task_id=task_id, title="ThinkPad E14", original_price=62000, currency="INR",
        country="IN", seller="Amazon India", source_url="https://www.amazon.in/dp/TEST",
        provider="demo", is_demo=True,
    )
    listings = repository.get_listings_for_task(task_id)
    assert len(listings) == 1
    assert listings[0].title == "ThinkPad E14"
    assert listings[0].original_price == 62000


def test_duplicate_listing_not_saved_twice():
    task_id = repository.create_task("req", "prod", "sum", "IN")
    kwargs = dict(task_id=task_id, title="ThinkPad", original_price=100, currency="INR",
                  seller="S", source_url="https://example.com/p", provider="demo", is_demo=True)
    first = repository.save_listing(**kwargs)
    second = repository.save_listing(**kwargs)
    assert first is not None and second is None
    assert len(repository.get_listings_for_task(task_id)) == 1


def test_task_complete_and_history_preserved():
    task_id = repository.create_task("req", "prod", "sum", "IN")
    repository.complete_task(task_id, 42)
    task = repository.get_task(task_id)
    assert task.status == "completed"
    assert task.listing_count == 42


def test_reopen_earlier_report():
    task_id = repository.create_task("Find a MacBook", "Apple MacBook", "summary", "US")
    repository.complete_task(task_id, 5)
    reopened = repository.get_task(task_id)
    assert reopened is not None
    assert reopened.original_request == "Find a MacBook"
    sources = repository.get_sources_for_task(task_id)
    assert sources == []


def test_settings_roundtrip():
    repository.set_setting("preferred_countries", "IN,US")
    assert repository.get_setting("preferred_countries") == "IN,US"
    assert "preferred_countries" in repository.all_settings()


def test_specs_json_roundtrip():
    task_id = repository.create_task("req", "prod", "sum", "IN")
    specs = {"ram_gb": 16, "storage_gb": 512}
    listing = repository.save_listing(
        task_id=task_id, title="X", original_price=1, currency="INR", seller="S",
        source_url="https://example.com/x", provider="demo", is_demo=True,
        specs_json=json.dumps(specs),
    )
    loaded = repository.get_listing(listing.id)
    assert json.loads(loaded.specs_json) == specs
