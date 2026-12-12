"""Currency conversion with cached exchange rates and recorded provenance.

Rates come from open.er-api.com (free, no key) or openexchangerates.org when
an app id is configured. Offline, deterministic fallback rates are used and
clearly marked, so comparisons never silently claim live accuracy.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import requests

from config.settings import settings
from utils.helpers import utc_now_iso
from utils.logger import get_logger

logger = get_logger("currency")

_CACHE_TTL = timedelta(hours=12)
_rate_cache: dict[str, tuple[datetime, dict[str, float]]] = {}

# Conservative offline fallbacks (USD-based), only used when no live source
# is reachable. Comparisons using these are marked as estimated.
FALLBACK_RATES_USD: dict[str, float] = {
    "USD": 1.0, "INR": 83.5, "GBP": 0.79, "AED": 3.67, "EUR": 0.92,
}


@dataclass
class ConversionResult:
    amount: float
    from_currency: str
    to_currency: str
    rate: float
    rate_timestamp: str
    rate_source: str
    is_estimate: bool

    @property
    def converted(self) -> float:
        return round(self.amount * self.rate, 2)


class CurrencyError(Exception):
    pass


def fetch_rates(base: str = "USD", force_refresh: bool = False) -> tuple[dict[str, float], str, str, bool]:
    """Return (rates, timestamp, source, is_estimate) with caching."""
    cached = _rate_cache.get(base)
    if cached and not force_refresh:
        ts, rates = cached
        if datetime.now(timezone.utc) - ts < _CACHE_TTL:
            return rates, ts.isoformat(timespec="seconds"), "cache", False

    is_estimate = False
    source = "offline-fallback"
    rates = dict(FALLBACK_RATES_USD)
    ts = datetime.now(timezone.utc)

    try:
        if settings.open_exchange_rates_app_id:
            url = f"https://openexchangerates.org/api/latest.json?app_id={settings.open_exchange_rates_app_id}"
        else:
            url = f"https://open.er-api.com/v6/latest/{base}"
        resp = requests.get(url, timeout=settings.request_timeout_seconds)
        resp.raise_for_status()
        payload = resp.json()
        fetched = payload.get("rates") or {}
        if base.upper() != "USD":
            usd_rate = fetched.get(base)
            if not usd_rate:
                raise CurrencyError(f"base currency {base} unavailable")
            fetched = {code: r / usd_rate for code, r in fetched.items()}
            fetched[base] = 1.0
        fetched.setdefault("USD", 1.0)
        if fetched:
            rates = {k.upper(): float(v) for k, v in fetched.items() if isinstance(v, (int, float))}
            source = "openexchangerates.org" if settings.open_exchange_rates_app_id else "open.er-api.com"
    except (requests.RequestException, CurrencyError, ValueError) as exc:
        is_estimate = True
        logger.warning("Exchange-rate fetch failed (%s); using offline fallback rates.", type(exc).__name__)

    _rate_cache[base] = (ts, rates)
    return rates, ts.isoformat(timespec="seconds"), source, is_estimate


def convert(amount: float, from_currency: str, to_currency: str) -> ConversionResult:
    from_currency = from_currency.upper()
    to_currency = to_currency.upper()
    if from_currency == to_currency:
        return ConversionResult(amount, from_currency, to_currency, 1.0, utc_now_iso(), "identity", False)
    rates, ts, source, _ = fetch_rates("USD")
    if from_currency not in rates or to_currency not in rates:
        raise CurrencyError(f"No exchange rate for {from_currency} -> {to_currency}")
    rate = rates[to_currency] / rates[from_currency]
    is_estimate = source == "offline-fallback"
    return ConversionResult(amount, from_currency, to_currency, rate, ts, source, is_estimate)


def to_inr(amount: float, from_currency: str) -> ConversionResult:
    return convert(amount, from_currency, "INR")
