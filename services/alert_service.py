"""Alert Service: target-price evaluation with currency conversion."""
from __future__ import annotations

from database import repository
from providers.currency_provider import CurrencyProvider
from utils.logger import get_logger

logger = get_logger("services.alert")


def evaluate_alerts(tracked_id: int, price: float, currency: str, inr_price: float | None) -> int:
    """Create alerts when the observed price meets the target. Returns count."""
    tracked = repository.get_tracked(tracked_id)
    if not tracked or tracked.target_price is None:
        return 0
    target = tracked.target_price
    target_currency = (tracked.target_currency or currency).upper()

    triggered = False
    if target_currency == currency.upper():
        triggered = price <= target
    elif inr_price is not None:
        currency_provider = CurrencyProvider()
        try:
            target_inr, _ = currency_provider.convert_to_inr(target, target_currency)
            triggered = inr_price <= target_inr
        except Exception as exc:
            logger.warning("Alert target conversion failed: %s", type(exc).__name__)
            return 0

    if not triggered:
        return 0
    title = tracked.title or tracked.model or f"product #{tracked.id}"
    if inr_price is not None:
        message = (f"Price alert: '{title}' dropped to {price:,.0f} {currency} "
                   f"(≈ ₹{inr_price:,.0f}), at or below your target "
                   f"{target:,.0f} {target_currency}.")
    else:
        message = (f"Price alert: '{title}' dropped to {price:,.0f} {currency}, "
                   f"at or below your target {target:,.0f} {target_currency}.")
    repository.add_alert(tracked_id, price, currency, inr_price,
                         target, target_currency, message)
    return 1
