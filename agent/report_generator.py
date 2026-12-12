"""Report Generator: assemble the seven-section research report."""
from __future__ import annotations

from agent.recommendation_agent import generate_recommendations
from agent.specification_agent import spec_difference_report
from agent.task_parser import ParsedTask
from services.comparison_service import ComparableView, cheapest_view
from utils.helpers import utc_now_iso


def build_report(original_request: str, task: ParsedTask,
                 views: list[ComparableView], source_rows: list[dict],
                 _unused: list, notes: list[str]) -> dict:
    recommendations = generate_recommendations(views)
    cheapest = cheapest_view(views)
    diffs: list[str] = []
    if len(views) >= 2:
        top = sorted([v for v in views if v.inr_price is not None],
                     key=lambda v: v.inr_price)[:2]
        if len(top) == 2:
            diffs = spec_difference_report(top[0].specs, top[1].specs)

    task_sources = source_rows

    return {
        "generated_at": utc_now_iso(),
        "section_a": {
            "original_request": original_request,
            "product_identified": task.summary(),
            "countries": [c.name for c in task.countries],
            "sources": task_sources,
            "listing_count": len(views),
            "completed_at": utc_now_iso(),
        },
        "section_b": [v for v in views],
        "section_c": {
            "top_two_differences": diffs,
            "by_listing": {v.title: v.specs for v in views},
        },
        "section_d": {
            v.title: {
                "original": f"{v.original_price:,.0f} {v.currency}",
                "inr": f"₹{v.inr_price:,.0f}" if v.inr_price else "conversion failed",
                "landed": f"₹{v.landed_cost_inr:,.0f}" if v.landed_cost_inr else None,
                "components": v.landed_components,
            }
            for v in views if v.country != "IN"
        },
        "section_e": recommendations,
        "section_f": {
            v.listing_id: {
                "seller": v.seller, "marketplace": v.marketplace,
                "url": v.source_url, "provider": v.provider,
                "is_demo": v.is_demo,
                "price_status": "live" if not v.is_demo else "simulated",
            }
            for v in views
        },
        "section_g": {
            "notes": notes,
            "cheapest": cheapest.title if cheapest else None,
            "rate_estimate_warning": any(v.rate_is_estimate for v in views),
        },
    }
