"""TEST 8, 9 & 10: tracking, price history, target alerts."""
from database import repository
from providers.base_provider import Listing
from services.alert_service import evaluate_alerts
from services.tracking_service import due_for_check, run_tracking_cycle, track_from_listing


def _track(target=None, target_currency="INR", currency="INR"):
    tracked = repository.add_tracked_product(
        title="Lenovo ThinkPad E14", brand="Lenovo", model="ThinkPad E14",
        country="IN", currency=currency, target_price=target,
        target_currency=target_currency, is_demo=True,
    )
    return tracked.id


def test_save_product_to_tracker():
    tracked_id = _track(target=55000)
    tracked = repository.get_tracked(tracked_id)
    assert tracked.title == "Lenovo ThinkPad E14"
    assert tracked.target_price == 55000


def test_record_historical_price():
    tracked_id = _track()
    inr = track_from_listing(tracked_id, Listing(
        title="ThinkPad E14", price=62000, currency="INR", provider="demo", is_demo=True))
    history = repository.get_history(tracked_id)
    assert len(history) == 1
    assert history[0].price == 62000
    assert inr == 62000
    tracked = repository.get_tracked(tracked_id)
    assert tracked.last_price == 62000
    assert tracked.last_checked_at is not None


def test_price_never_overwritten():
    tracked_id = _track()
    track_from_listing(tracked_id, Listing(title="P", price=62000, currency="INR",
                                           provider="demo", is_demo=True))
    track_from_listing(tracked_id, Listing(title="P", price=61000, currency="INR",
                                           provider="demo", is_demo=True))
    history = repository.get_history(tracked_id)
    assert [h.price for h in history] == [62000, 61000]


def test_alert_triggers_when_below_target():
    tracked_id = _track(target=55000)
    count = evaluate_alerts(tracked_id, 53999, "INR", 53999)
    assert count == 1
    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].trigger_price == 53999


def test_no_alert_above_target():
    tracked_id = _track(target=50000)
    assert evaluate_alerts(tracked_id, 53999, "INR", 53999) == 0
    assert repository.list_alerts() == []


def test_tracking_cycle_checks_and_alerts():
    tracked_id = _track(target=500000)  # far above any demo price
    summary = run_tracking_cycle()
    assert summary and summary[0]["status"] == "checked"
    history = repository.get_history(tracked_id)
    assert history, "cycle should append price points"
    alerts = repository.list_alerts()
    assert alerts, "target far above the demo price must trigger"


def test_due_for_check_respects_interval():
    tracked = repository.get_tracked(_track())
    assert due_for_check(tracked) is True  # never checked
    track_from_listing(tracked.id, Listing(title="P", price=100, currency="INR",
                                           provider="demo", is_demo=True))
    tracked = repository.get_tracked(tracked.id)
    assert due_for_check(tracked) is False  # checked just now
    assert due_for_check(tracked, interval_minutes=0) is True
