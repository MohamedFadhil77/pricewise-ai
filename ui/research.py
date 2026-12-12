"""PAGE 2: AI Research - natural-language research with live agent activity."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from agent.orchestrator import run_research
from database import repository
from ui.styles import info_note, warn_note

PLACEHOLDER = ("Find me the cheapest Lenovo ThinkPad with 16 GB RAM and 512 GB SSD "
               "across India, USA, UAE and Germany.")


def render() -> None:
    st.subheader("AI Research")
    st.caption("Describe the product you want. The agent parses your request, "
               "searches every configured provider per country, converts to INR and "
               "builds a full report.")

    request = st.text_area("Research task", height=110, placeholder=PLACEHOLDER,
                           key="research_input")

    col1, col2 = st.columns([1, 3])
    start = col1.button("Start research", type="primary", disabled=not request.strip())
    use_ai = col2.checkbox("Use AI parsing when a Gemini key is configured",
                           value=True, key="research_use_ai")

    if start:
        _run(request.strip(), use_ai)

    if "last_result" in st.session_state:
        _show_report(st.session_state["last_result"])


def _run(request: str, use_ai: bool) -> None:
    activity = st.empty()
    stages: list[str] = []

    def progress(stage: str, detail: str = "") -> None:
        stages.append(f"**{stage}** {detail}".strip())
        activity.markdown(
            '<div class="pw-card"><b>Agent activity</b><ul>'
            + "".join(f"<li>{s}</li>" for s in stages[-8:]) + "</ul></div>",
            unsafe_allow_html=True)

    try:
        with st.spinner("Researching..."):
            result = run_research(request, use_ai=use_ai, progress_callback=progress)
        st.session_state["last_result"] = result
        st.session_state["last_activity"] = stages
    except Exception as exc:
        st.error(f"Research failed: {type(exc).__name__}: {exc}. "
                 "One provider failing does not stop the others - check the log for details.")


def _show_report(result) -> None:
    report = result.report
    a = report["section_a"]

    st.subheader("Section A · Search summary")
    info_note(
        f"**Request:** {a['original_request']}<br>"
        f"**Parsed:** {result.parsed_summary}<br>"
        f"**Countries:** {', '.join(a['countries'])} · **Listings:** {a['listing_count']} "
        f"· **Completed:** {a['completed_at']}")
    _source_table(a["sources"])

    if not result.views:
        warn_note("No listings were found. Try a broader query or check provider keys in Settings.")
        return

    st.subheader("Section B · Price comparison")
    df = _price_table(result.views)
    sort_by = st.selectbox("Sort by", ["INR price", "Country", "Seller", "Rating", "Exact match"])
    key_map = {"INR price": "INR price", "Country": "Country", "Seller": "Seller",
               "Rating": "Rating", "Exact match": "Match"}
    df = df.sort_values(key_map[sort_by], na_position="last")
    st.dataframe(df, use_container_width=True, height=420)

    st.subheader("Section C · Specification comparison")
    _spec_table(result.views)

    st.subheader("Section D · International cost (estimates)")
    _import_table(result.views)

    st.subheader("Section E · Recommendations")
    for rec in report["section_e"]:
        if rec.view:
            v = rec.view
            st.markdown(
                f'<div class="pw-card"><b>{rec.label}</b><br>'
                f'{v.title}<br><span style="color:var(--accent);font-weight:600">'
                f'₹{v.inr_price:,.0f}</span> '
                f'<span style="color:var(--text-dim)">({v.currency} {v.original_price:,.0f} · '
                f'{v.country} · {v.seller or "?"})</span><br>'
                f'<span style="color:var(--text-dim);font-size:0.9em">{rec.reason}</span></div>',
                unsafe_allow_html=True)
        else:
            warn_note(f"**{rec.label}** — {rec.reason}")

    st.subheader("Section F · Sources")
    _sources_table(result.views)

    st.subheader("Section G · Agent notes")
    notes = report["section_g"]["notes"]
    if not notes:
        st.caption("No outstanding issues.")
    for note in notes:
        warn_note(note)
    if report["section_g"].get("rate_estimate_warning"):
        warn_note("Exchange rates came from the offline fallback table — treat INR "
                  "conversions as estimates until a live rates source is reachable.")


def _source_table(rows: list[dict]) -> None:
    if not rows:
        st.caption("No provider calls recorded.")
        return
    data = [{
        "Provider": r["provider"],
        "Country": r["country"],
        "Status": r["status"],
        "Listings": r["listing_count"],
        "Detail": r["detail"] or "",
    } for r in rows]
    st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)


def _price_table(views) -> pd.DataFrame:
    rows = [{
        "Product": v.title[:60],
        "Model": v.model or "",
        "Country": v.country or "",
        "Seller": v.seller or "",
        "Original price": f"{v.original_price:,.0f} {v.currency}",
        "INR price": v.inr_price,
        "Match": (v.match_class or "").replace("_", " "),
        "Condition": v.condition,
        "Data": "SIMULATED" if v.is_demo else "LIVE",
        "Listing ID": v.listing_id,
    } for v in views]
    return pd.DataFrame(rows)


def _spec_table(views) -> None:
    spec_keys = ["processor", "ram_gb", "storage_gb", "display_inches", "gpu", "os", "warranty"]
    labels = {"processor": "Processor", "ram_gb": "RAM (GB)", "storage_gb": "Storage (GB)",
              "display_inches": "Display (in)", "gpu": "Graphics", "os": "OS", "warranty": "Warranty"}
    selected = st.multiselect(
        "Select products to compare (default: 3 cheapest)",
        options=[v.title for v in views],
        default=[v.title for v in sorted([v for v in views if v.inr_price],
                                          key=lambda v: v.inr_price)[:3]],
        key="spec_compare_select")
    if not selected:
        st.caption("Select at least one product.")
        return
    rows = {"Specification": [labels[k] for k in spec_keys]}
    for title in selected:
        view = next(v for v in views if v.title == title)
        specs = view.specs or {}
        rows[title[:40]] = [str(specs.get(k, "—")) or "—" for k in spec_keys]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _import_table(views) -> None:
    intl = [v for v in views if v.country != "IN"]
    if not intl:
        st.caption("No international listings in this search.")
        return
    rows = []
    for v in intl:
        comp = v.landed_components or {}
        rows.append({
            "Product": v.title[:50], "Country": v.country,
            "Original": f"{v.original_price:,.0f} {v.currency}",
            "Converted INR": f"₹{(comp.get('converted') or v.inr_price or 0):,.0f}",
            "Shipping": f"₹{(comp.get('shipping') or 0):,.0f}",
            "Customs duty": f"₹{(comp.get('duty') or 0):,.0f}",
            "IGST": f"₹{(comp.get('igst') or 0):,.0f}",
            "Est. landed cost": f"₹{v.landed_cost_inr:,.0f}" if v.landed_cost_inr else "unavailable",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    warn_note("All landed costs are **estimates** based on the published CBIC slabs cited in the "
              "report. Actual duties vary by product classification and courier handling. "
              "If a rate could not be established the row shows 'unavailable'.")


def _sources_table(views) -> None:
    rows = [{
        "Seller": v.seller or "—",
        "Marketplace": v.marketplace or v.provider or "—",
        "Country": v.country,
        "Price status": "SIMULATED" if v.is_demo else "LIVE",
        "Link": v.source_url or "—",
    } for v in views]
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
    clickable = [v for v in views if v.source_url]
    if clickable:
        st.caption("Open a listing:")
        for v in clickable[:8]:
            st.markdown(f"- [{v.title[:70]}]({v.source_url}) — {v.seller or ''} ({v.country})")


def _load_specs(listing_id: int) -> dict:
    listing = repository.get_listing(listing_id)
    return json.loads(listing.specs_json) if listing and listing.specs_json else {}
