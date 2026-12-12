"""PAGE 4: Price Tracker - tracked products, history charts, target alerts."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import repository
from services.tracking_service import run_tracking_cycle
from ui.styles import warn_note


def render() -> None:
    st.subheader("Price Tracker")
    st.caption("Tracked prices are recorded every time the tracker runs while the "
               "application is open. Nothing is monitored after you close it.")

    tracked = repository.list_tracked_products()
    alerts = repository.list_alerts(limit=10)

    if alerts and any(not a.seen for a in alerts):
        warn_note("🔔 " + " ".join(a.message for a in alerts if not a.seen)[:600])
        if st.button("Mark alerts as read"):
            repository.mark_alerts_seen()
            st.rerun()

    left, right = st.columns([2, 1])
    with left:
        if not tracked:
            st.info("No tracked products yet. Add one below or from a research report.")
            return
        rows = []
        for t in tracked:
            history = repository.get_history(t.id)
            change = ""
            if len(history) >= 2:
                prev, last = history[-2], history[-1]
                if prev.price and last.price:
                    pct = (last.price - prev.price) / prev.price * 100
                    change = f"{'🟢' if pct < 0 else '🔴'} {pct:+.1f}%"
            rows.append({
                "Product": t.title[:55], "Country": t.country or "—",
                "Seller": t.seller or "—", "Last price": t.last_price,
                "Currency": t.currency, "Target": t.target_price,
                "Target currency": t.target_currency, "Change": change,
                "Checked": f"{t.last_checked_at:%Y-%m-%d %H:%M} UTC" if t.last_checked_at else "never",
                "Points": len(history), "Active": t.active,
                "ID": t.id,
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, height=300)
    with right:
        st.markdown("#### Run tracker now")
        st.caption("Re-checks every tracked product whose interval elapsed "
                   "(demo data when no live provider is configured).")
        if st.button("▶ Check prices now", type="primary"):
            summary = run_tracking_cycle()
            checked = [s for s in summary if s.get("status") == "checked"]
            changed = [s for s in checked if s.get("changed")]
            st.success(f"Checked {len(checked)} product(s); {len(changed)} price change(s).")
            for s in summary[:5]:
                st.caption(str(s))

    st.subheader("Price history")
    options = {f"{t.title[:50]} (#{t.id})": t.id for t in tracked}
    chosen = st.selectbox("Product", list(options.keys()))
    t = repository.get_tracked(options[chosen])
    history = repository.get_history(t.id)
    if len(history) < 2:
        st.caption("Not enough history yet — run the tracker again to add points.")
    else:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[h.checked_at for h in history], y=[h.price for h in history],
            mode="lines+markers", name=f"Price ({t.currency})",
            line={"color": "#4f8cff", "width": 2}))
        if t.target_price:
            fig.add_hline(y=t.target_price, line_dash="dash", line_color="#38c9a8",
                          annotation_text=f"Target {t.target_price:,.0f} {t.target_currency}")
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font={"color": "#e6ecf7"}, height=340,
            margin={"l": 10, "r": 10, "t": 30, "b": 10})
        st.plotly_chart(fig, use_container_width=True)

    st.dataframe(pd.DataFrame([{
        "Checked at": f"{h.checked_at:%Y-%m-%d %H:%M} UTC",
        "Price": h.price, "Currency": h.currency,
        "INR": h.inr_price, "Provider": h.provider or "—",
        "Data": "SIMULATED" if h.is_demo else "LIVE",
    } for h in reversed(history)]), use_container_width=True, hide_index=True)

    _manage_section(t.id)


def _manage_section(current_id: int) -> None:
    st.subheader("Manage tracking")
    with st.form("add_tracked", border=True):
        st.markdown("**Add a product to track**")
        title = st.text_input("Product title", placeholder="Lenovo ThinkPad E14 Gen 5")
        c1, c2, c3 = st.columns(3)
        brand = c1.text_input("Brand", placeholder="Lenovo")
        model = c2.text_input("Model", placeholder="ThinkPad E14 Gen 5")
        country = c3.selectbox("Country", ["IN", "US", "GB", "AE", "DE"])
        c1, c2, c3 = st.columns(3)
        source_url = c1.text_input("Listing URL (optional)")
        seller = c2.text_input("Seller (optional)")
        currency = c3.selectbox("Listing currency", ["INR", "USD", "GBP", "AED", "EUR"])
        c1, c2, c3 = st.columns(3)
        target = c1.number_input("Target price", min_value=0.0, value=55000.0, step=1000.0)
        target_currency = c2.selectbox("Target currency", ["INR", "USD", "GBP", "AED", "EUR"])
        interval = c3.number_input("Check interval (minutes)", min_value=5, value=60, step=5)
        if st.form_submit_button("Track product"):
            if not title.strip():
                st.error("Product title is required.")
            else:
                repository.add_tracked_product(
                    title=title.strip(), brand=brand.strip() or None,
                    model=model.strip() or None, source_url=source_url.strip() or None,
                    seller=seller.strip() or None, country=country,
                    currency=currency, target_price=target or None,
                    target_currency=target_currency,
                    check_interval_minutes=int(interval),
                    is_demo=source_url.strip() == "",
                )
                st.success(f"Tracking '{title.strip()}'.")
                st.rerun()

    with st.form("target_form", border=True):
        st.markdown("**Set target price for an existing tracked product**")
        tracked_items = repository.list_tracked_products()
        pick = st.selectbox("Tracked product",
                            [f"{t.title[:50]} (#{t.id})" for t in tracked_items])
        new_target = st.number_input("New target price", min_value=0.0, value=0.0, step=500.0)
        if st.form_submit_button("Update target"):
            tid = int(pick.split("(#")[1].rstrip(")"))
            repository.set_tracked_target(tid, new_target or None, "INR")
            st.success("Target updated.")
            st.rerun()

    removable = st.selectbox("Remove tracked product",
                             [f"{t.title[:50]} (#{t.id})" for t in tracked_items] if tracked_items else [])
    if tracked_items and st.button("Remove"):
        tid = int(removable.split("(#")[1].rstrip(")"))
        repository.remove_tracked_product(tid)
        st.success("Removed.")
        st.rerun()
