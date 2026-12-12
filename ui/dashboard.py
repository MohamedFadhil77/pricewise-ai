"""PAGE 1: Dashboard - overview, recent research, alerts."""
from __future__ import annotations

import streamlit as st

from config.settings import settings
from database import repository
from ui.styles import hero, kpi_row, warn_note


def render() -> None:
    hero("PRICEWISE AI", "Research products across countries, compare in INR, track prices.")

    tasks = repository.list_tasks(limit=5)
    tracked = repository.list_tracked_products(active_only=True)
    alerts = repository.list_alerts(limit=5)
    live_providers = _live_provider_count()

    kpi_row([
        (str(len(tasks)), "Recent research tasks"),
        (str(len(tracked)), "Tracked products"),
        (str(len([a for a in alerts if not a.seen])), "Unread price alerts"),
        (f"{live_providers} live" if live_providers else "demo", "Data providers"),
    ])
    st.write("")

    if not settings.has_serpapi and not settings.has_ebay:
        warn_note(
            "No live product-data provider is configured. Research runs in "
            "**demo mode** with clearly marked simulated listings. Add a SerpApi "
            "or eBay key in **Settings** to search real marketplaces.")

    left, right = st.columns([2, 1])
    with left:
        st.subheader("Recent research")
        if not tasks:
            st.info("No research yet. Open **AI Research** and describe what you want to find.")
        for task in tasks:
                status_color = {"completed": "🟢", "running": "🟡", "failed": "🔴"}.get(task.status, "⚪")
                st.markdown(
                    f'<div class="pw-card"><b>{status_color} {task.parsed_product or task.original_request[:60]}</b>'
                    f'<br><span style="color:var(--text-dim)">{task.created_at:%Y-%m-%d %H:%M} UTC · '
                    f'{task.listing_count} listings · {task.countries or "all countries"}</span></div>',
                    unsafe_allow_html=True)

    with right:
        st.subheader("Latest alerts")
        if not alerts:
            st.caption("No price alerts yet. Track a product and set a target price.")
        for alert in alerts:
            icon = "🔔" if not alert.seen else "✅"
            st.markdown(f'<div class="pw-card">{icon} {alert.message}</div>',
                        unsafe_allow_html=True)
        if alerts and any(not a.seen for a in alerts):
            if st.button("Mark all alerts as read"):
                repository.mark_alerts_seen()
                st.rerun()


def _live_provider_count() -> int:
    try:
        from services.search_service import ProviderRegistry
        return len(ProviderRegistry(include_demo=False).active())
    except Exception:
        return 0
