"""Currency-rate provider wrapper: fetch + persist rates used for comparisons."""
from __future__ import annotations

from dataclasses import dataclass

from config.settings import settings
from database import repository
from utils import currency as currency_util


@dataclass
class RateInfo:
    base: str
    quote: str
    rate: float
    source: str
    fetched_at: str
    is_estimate: bool


class CurrencyProvider:
    """Fetches USD-based rates, caches them, records every rate actually used."""

    def get_rate(self, base: str, quote: str, force_refresh: bool = False) -> RateInfo:
        base, quote = base.upper(), quote.upper()
        rates, ts, source, _ = currency_util.fetch_rates("USD", force_refresh=force_refresh)
        rate = 1.0 if base == quote else rates.get(quote, 0) / rates.get(base, 0)
        is_estimate = source == "offline-fallback"
        rate_info = RateInfo(base, quote, round(rate, 6), source, ts, is_estimate)
        try:
            repository.record_exchange_rate(base, quote, rate_info.rate, source, is_estimate)
        except Exception:
            pass
        return rate_info

    def convert_to_inr(self, amount: float, from_currency: str) -> tuple[float, RateInfo]:
        info = self.get_rate(from_currency, settings.base_currency)
        return round(amount * info.rate, 2), info
