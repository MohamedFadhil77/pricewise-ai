"""PRICEWISE AI - local-first AI product research & price tracking agent.

Run:  streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings
from database import repository
from database.db import db_healthcheck, init_db
from ui import comparison, dashboard, history, research, settings as settings_page, tracker
from ui.styles import apply_theme

st.set_page_config(
    page_title="PRICEWISE AI",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGES = {
    "🏠 Dashboard": dashboard,
    "🔎 AI Research": research,
    "⚖️ Product Comparison": comparison,
    "📈 Price Tracker": tracker,
    "🕘 Search History": history,
    "⚙️ Settings": settings_page,
}


def main() -> None:
    apply_theme()
    with st.sidebar:
        st.markdown(
            '<h2 style="color:var(--accent);margin-bottom:0">PRICEWISE AI</h2>'
            '<p style="color:var(--text-dim);font-size:0.85rem">'
            'International price research agent</p>',
            unsafe_allow_html=True,
        )
        registry = _registry_snapshot()
        mode = "Demo mode (simulated data)" if not registry else "Live + demo providers"
        st.markdown(f'<span class="badge badge-live">{mode}</span>', unsafe_allow_html=True)
        if settings.has_ai:
            st.markdown('<span class="badge badge-live">AI: Gemini</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="badge badge-demo">AI: deterministic fallback</span>',
                        unsafe_allow_html=True)
        page = st.radio("Navigation", list(PAGES.keys()), label_visibility="collapsed")
        st.caption("Beta · personal local use · prices from configured providers")

    try:
        init_db()
        db_ok = db_healthcheck()
    except Exception as exc:
        st.error(f"Database initialization failed: {type(exc).__name__}. "
                 f"Check that ./data is writable.")
        return
    if not db_ok:
        st.error("Database healthcheck failed. See logs/pricewise.log for details.")
        return

    PAGES[page].render()


def _registry_snapshot() -> list[str]:
    try:
        from services.search_service import ProviderRegistry
        return [p.name for p in ProviderRegistry(include_demo=False).active()]
    except Exception:
        return []


if __name__ == "__main__":
    main()
