"""Recommendation Agent: pick the five requested recommendation categories.

Deterministic scoring so every recommendation is explainable.
"""
from __future__ import annotations

from dataclasses import dataclass

from services.comparison_service import (
    ComparableView, best_domestic, best_international, best_value,
    cheapest_exact, cheapest_view,
)
from agent.specification_agent import missing_critical_specs


@dataclass
class Recommendation:
    label: str
    view: ComparableView | None
    reason: str


def _reason(view: ComparableView) -> str:
    bits = []
    if view.inr_price is not None:
        bits.append(f"₹{view.inr_price:,.0f} converted")
    if view.country:
        bits.append(view.country)
    if view.seller:
        bits.append(f"sold by {view.seller}")
    if view.match_class:
        bits.append(view.match_class.replace("_", " "))
    return ", ".join(bits)


def generate_recommendations(views: list[ComparableView],
                             home_country: str = "IN") -> list[Recommendation]:
    recommendations: list[Recommendation] = []

    def add(label: str, view: ComparableView | None, why: str) -> None:
        recommendations.append(Recommendation(label, view,
                                              why if view else "No qualifying listing found."))

    cheapest = cheapest_view(views)
    add("Cheapest listed price", cheapest,
        f"Lowest converted price overall ({_reason(cheapest)})." if cheapest else "")

    exact = cheapest_exact(views)
    add("Cheapest exact configuration", exact,
        f"Cheapest listing matching the requested configuration ({_reason(exact)})." if exact else "")

    value = best_value(views)
    add("Best value for money", value,
        ("Cheapest listing with complete critical specifications "
         f"({len(missing_critical_specs(value.specs))} specs missing)"
         if value and value.specs else "Cheapest listing with complete specifications.")
        if value else "")

    domestic = best_domestic(views, home_country)
    add(f"Best option available in {home_country}", domestic,
        f"Cheapest new-condition domestic listing ({_reason(domestic)})." if domestic else "")

    intl = best_international(views, home_country)
    add("Best international option (after import costs)", intl,
        (f"Landed cost ≈ ₹{intl.landed_cost_inr:,.0f} including estimated duties"
         if intl and intl.landed_cost_inr else "Cheapest international listing after duties")
        if intl else "No international listing with a reliable import estimate.")

    return recommendations
