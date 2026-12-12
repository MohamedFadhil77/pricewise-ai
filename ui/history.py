"""PAGE 5: Search History - reopen previous research reports."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from database import repository
from services.comparison_service import enrich_listings
from ui.styles import info_note


def render() -> None:
    st.subheader("Search History")
    tasks = repository.list_tasks(limit=100)
    if not tasks:
        st.info("No research tasks yet.")
        return

    rows = [{
        "Task": f"#{t.id}", "Date": f"{t.created_at:%Y-%m-%d %H:%M} UTC",
        "Product": t.parsed_product or "—", "Countries": t.countries or "all",
        "Listings": t.listing_count, "Status": t.status,
        "Request": t.original_request[:80],
    } for t in tasks]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    options = {f"#{t.id} · {(t.parsed_product or t.original_request)[:55]} "
               f"({t.created_at:%Y-%m-%d %H:%M})": t.id for t in tasks}
    chosen = st.selectbox("Reopen a report", list(options.keys()))
    task_id = options[chosen]
    task = repository.get_task(task_id)
    if st.button("Open this report"):
        st.session_state["reopen_task_id"] = task_id

    if st.session_state.get("reopen_task_id") == task_id:
        info_note(f"**Original request:** {task.original_request}")
        sources = repository.get_sources_for_task(task_id)
        st.markdown("**Data sources**")
        st.dataframe(pd.DataFrame([{
            "Provider": s.provider, "Country": s.country, "Status": s.status,
            "Listings": s.listing_count, "Detail": s.detail or "",
            "Searched at": f"{s.searched_at:%Y-%m-%d %H:%M} UTC",
        } for s in sources]), use_container_width=True, hide_index=True)

        views = enrich_listings(task_id)
        if views:
            st.markdown("**Saved listings**")
            st.dataframe(pd.DataFrame([{
                "Product": v.title[:55], "Country": v.country, "Seller": v.seller or "—",
                "Original": f"{v.original_price:,.0f} {v.currency}", "INR": v.inr_price,
                "Data": "SIMULATED" if v.is_demo else "LIVE",
            } for v in views]), use_container_width=True, height=360)
            with st.expander("Delete this task"):
                st.caption("Deletes the task, its listings and source records. "
                           "Price history of tracked products is never touched.")
                if st.button("Confirm delete"):
                    repository.delete_task(task_id)
                    st.session_state.pop("reopen_task_id", None)
                    st.success("Task deleted.")
                    st.rerun()
