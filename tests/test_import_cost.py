"""TEST 4: import cost analysis uses documented slabs and marks estimates."""
from services.import_cost_service import (
    UNAVAILABLE_MESSAGE, ImportEstimate, estimate_import_cost,
)


def test_laptop_import_estimate_structure():
    estimate = estimate_import_cost("laptop", 1000, "USD", shipping_original=40)
    assert estimate.available
    assert estimate.landed_cost_inr > estimate.converted_price_inr + estimate.shipping_inr
    assert estimate.customs_duty_inr > 0
    assert estimate.igst_inr > 0
    assert estimate.is_estimate
    assert estimate.unconfirmed_charges


def test_unknown_category_unavailable():
    estimate = estimate_import_cost("jet_engine", 1000000, "USD")
    assert not estimate.available
    assert estimate.unavailable_reason == UNAVAILABLE_MESSAGE


def test_duty_math_matches_slab():
    estimate = estimate_import_cost("laptop", 1000, "USD", shipping_original=0)
    converted = estimate.converted_price_inr
    expected_bcd = converted * 0.20
    assert abs(estimate.customs_duty_inr - expected_bcd) < 0.5


def test_no_shipping_defaults_zero():
    estimate = estimate_import_cost("monitor", 200, "EUR")
    assert estimate.shipping_inr == 0.0
    assert estimate.available
