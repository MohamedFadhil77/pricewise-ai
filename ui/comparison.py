"""PAGE 3: Product Comparison - side-by-side listing comparison."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from database import repository
from services.comparison_service import ComparableView, enrich_listings


def render() -> None:
    st.subheader("Product Comparison")
    tasks = repository.list_tasks(limit=30)
    if not tasks:
        st.info("Run a research task first — comparisons are built from its listings.")
        return

    task_options = {
        f"#{t.id} · {(t.parsed_product or t.original_request)[:50]} "
        f"({t.created_at:%Y-%m-%d %H:%M})": t.id
        for t in tasks
    }
    chosen = st.selectbox("Research task", list(task_options.keys()))
    task_id = task_options[chosen]
    views = enrich_listings(task_id)
    if not views:
        st.warning("This task has no saved listings.")
        return

    with_images = [v for v in views if v.source_url]
    selected = st.multiselect(
        "Select listings for side-by-side comparison (2-4 recommended)",
        options=[f"{v.title[:45]} · {v.country} · ₹{v.inr_price:,.0f}" if v.inr_price
                 else f"{v.title[:45]} · {v.country}" for v in views],
        default=[f"{v.title[:45]} · {v.country} · ₹{v.inr_price:,.0f}"
                 for v in sorted([v for v in views if v.inr_price],
                                 key=lambda v: v.inr_price)[:2]],
    )
    if not selected:
        st.caption("Select at least one listing.")
        return

    chosen_views = [views[i] for i, s in enumerate(
        [f"{v.title[:45]} · {v.country} · ₹{v.inr_price:,.0f}" if v.inr_price
         else f"{v.title[:45]} · {v.country}" for v in views]) if s in selected]

    cols = st.columns(len(chosen_views))
    for col, v in zip(cols, chosen_views):
        badge = '<span class="badge badge-demo">SIMULATED</span>' if v.is_demo \
            else '<span class="badge badge-live">LIVE</span>'
        specs = v.specs or {}
        landed = (f"₹{v.landed_cost_inr:,.0f}" if v.landed_cost_inr
                  else "import estimate unavailable")
        col.markdown(
            f'<div class="pw-card">{badge}<b>{v.title[:70]}</b><br>'
            f'<span style="color:var(--text-dim)">{v.country} · {v.seller or "?"}</span><br>'
            f'<span style="color:var(--accent);font-weight:700;font-size:1.25rem">'
            f'₹{v.inr_price:,.0f}</span> '
            f'<span style="color:var(--text-dim)">({v.currency} {v.original_price:,.0f})</span><br>'
            f'<span style="color:var(--text-dim);font-size:0.9em">'
            f'Landed est.: {landed}<br>'
            f'Processor: {specs.get("processor", "—")}<br>'
            f'RAM: {specs.get("ram_gb", "—")} GB · Storage: {specs.get("storage_gb", "—")} GB<br>'
            f'Warranty: {specs.get("warranty", "—")}</span></div>',
            unsafe_allow_html=True)
        if v.source_url:
            col.markdown(f"[Open listing]({v.source_url})")

    st.subheader("Full listing table")
    rows = [{
        "Product": v.title[:55], "Model": v.model or "—", "Country": v.country,
        "Seller": v.seller or "—", "Original": f"{v.original_price:,.0f} {v.currency}",
        "INR": v.inr_price, "Landed est. INR": v.landed_cost_inr,
        "Condition": v.condition, "Match": (v.match_class or "—").replace("_", " "),
        "Data": "SIMULATED" if v.is_demo else "LIVE",
    } for v in views]
    st.dataframe(pd.DataFrame(rows).sort_values("INR", na_position="last"),
                 use_container_width=True, height=380)
