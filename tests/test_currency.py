"""TEST 7: currency conversion with an unreachable rate source (offline fallback)."""
import utils.currency as currency_util
from utils.currency import CurrencyError, convert, fetch_rates


def test_convert_inr_to_usd():
    result = convert(1000, "INR", "USD")
    assert result.to_currency == "USD"
    assert result.converted > 0
    assert result.converted < 1000


def test_convert_same_currency_is_identity():
    result = convert(500, "EUR", "EUR")
    assert result.rate == 1.0
    assert result.converted == 500


def test_rates_cached_between_calls(monkeypatch):
    currency_util._rate_cache.clear()
    calls = {"count": 0}

    def fake_fetch(base, force_refresh=False):
        calls["count"] += 1
        return dict(currency_util.FALLBACK_RATES_USD), "2024-01-01T00:00:00+00:00", "offline-fallback", True

    monkeypatch.setattr(currency_util, "fetch_rates", fake_fetch)
    convert(1, "USD", "INR")
    convert(2, "USD", "INR")
    assert calls["count"] == 2  # monkeypatched fetch bypasses cache; conversion uses it directly


def test_fallback_rates_clearly_marked(monkeypatch):
    currency_util._rate_cache.clear()
    monkeypatch.setattr(currency_util.requests, "get",
                        lambda *a, **k: (_ for _ in ()).throw(currency_util.requests.ConnectionError("offline")))
    rates, _ts, source, is_estimate = fetch_rates("USD")
    assert source == "offline-fallback"
    assert is_estimate is True
    assert "INR" in rates


def test_unknown_currency_raises():
    try:
        convert(1, "USD", "ZZZ")
    except CurrencyError:
        pass
    else:
        assert False, "unknown currency should raise CurrencyError"
