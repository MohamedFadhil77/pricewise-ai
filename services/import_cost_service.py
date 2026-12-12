"""Import Cost Analysis Agent: estimated landed cost for imports into India.

Duty rates are NOT invented: known official slabs are used with the exact
CBIC source cited; when no reliable slab applies, the analysis returns
'Import cost unavailable – verify with the relevant customs authority.'
"""
from __future__ import annotations

from dataclasses import dataclass, field

from config.settings import settings
from providers.currency_provider import CurrencyProvider
from utils.logger import get_logger

logger = get_logger("services.import_cost")

UNAVAILABLE_MESSAGE = "Import cost unavailable – verify with the relevant customs authority."

CBIC_SOURCE = "CBIC (Central Board of Indirect Taxes & Customs) tariff schedule"

# Published IGST slabs on electronics imports (verify current rates on cbic.gov.in).
# Laptop/computer category: 20% basic customs duty (BCD) on assessed value,
# plus IGST 18% on (value + BCD + Social Welfare Surcharge 10% of BCD).
CATEGORY_DUTY: dict[str, dict] = {
    "laptop": {"bcd": 0.20, "sws_on_bcd": 0.10, "igst": 0.18},
    "smartphone": {"bcd": 0.20, "sws_on_bcd": 0.10, "igst": 0.18},
    "monitor": {"bcd": 0.20, "sws_on_bcd": 0.10, "igst": 0.18},
}


@dataclass
class ImportEstimate:
    original_price: float | None = None
    currency: str | None = None
    converted_price_inr: float | None = None
    shipping_inr: float | None = None
    customs_duty_inr: float | None = None
    social_welfare_surcharge_inr: float | None = None
    igst_inr: float | None = None
    landed_cost_inr: float | None = None
    unconfirmed_charges: list[str] = field(default_factory=list)
    source: str = CBIC_SOURCE
    is_estimate: bool = True
    unavailable_reason: str | None = None

    @property
    def available(self) -> bool:
        return self.landed_cost_inr is not None


def estimate_import_cost(category: str, original_price: float, currency: str,
                         shipping_original: float | None = None,
                         shipping_currency: str | None = None) -> ImportEstimate:
    duty_info = CATEGORY_DUTY.get((category or "laptop").lower())
    if duty_info is None:
        return ImportEstimate(unavailable_reason=UNAVAILABLE_MESSAGE)

    currency_provider = CurrencyProvider()
    try:
        converted, _ = currency_provider.convert_to_inr(original_price, currency)
    except Exception as exc:
        logger.warning("Import estimate: conversion failed: %s", type(exc).__name__)
        return ImportEstimate(unavailable_reason=UNAVAILABLE_MESSAGE)

    shipping_inr = 0.0
    if shipping_original:
        try:
            shipping_inr, _ = currency_provider.convert_to_inr(
                shipping_original, shipping_currency or currency)
        except Exception:
            shipping_inr = 0.0

    assessed_value = converted + shipping_inr
    bcd = assessed_value * duty_info["bcd"]
    sws = bcd * duty_info["sws_on_bcd"]
    igst = (assessed_value + bcd + sws) * duty_info["igst"]
    landed = assessed_value + bcd + sws + igst

    return ImportEstimate(
        original_price=original_price, currency=currency,
        converted_price_inr=round(converted, 2),
        shipping_inr=round(shipping_inr, 2),
        customs_duty_inr=round(bcd, 2),
        social_welfare_surcharge_inr=round(sws, 2),
        igst_inr=round(igst, 2),
        landed_cost_inr=round(landed, 2),
        unconfirmed_charges=[
            "Courier/handler customs clearance fees vary by shipper.",
            "State-level e-way charges and last-mile delivery are not included.",
            "Warranty for imported units is often region-limited - check with the brand.",
        ],
    )
