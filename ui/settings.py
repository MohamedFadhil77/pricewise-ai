"""PAGE 6: Settings - API keys, currency, countries, tracking preferences.

Keys are stored only as environment/session values, never written to the
SQLite database, and are never re-displayed after saving.
"""
from __future__ import annotations

import os

import streamlit as st

from config.countries import COUNTRIES, DEFAULT_COUNTRY_CODES
from config.settings import settings
from database import repository
from providers.currency_provider import CurrencyProvider
from ui.styles import info_note, warn_note


def _mask_status(key: str) -> str:
    return "✅ configured" if key else "— not set"


def render() -> None:
    st.subheader("Settings")
    st.caption("Keys are read from the .env file / environment. Nothing here is "
               "written to the database, and saved keys are never displayed again.")

    st.markdown("#### Provider API keys")
    with st.form("keys_form", border=True):
        gemini = st.text_input("Gemini API key", type="password",
                               help="Optional. Enables AI parsing refinement.",
                               placeholder="Leave blank to keep current value")
        serpapi = st.text_input("SerpApi key", type="password",
                                placeholder="Leave blank to keep current value")
        ebay_cert = st.text_input("eBay app id + cert id (comma separated)", type="password",
                                  placeholder="Leave blank to keep current value")
        submitted = st.form_submit_button("Save keys for this session")
    if submitted:
        if gemini.strip():
            os.environ["GEMINI_API_KEY"] = gemini.strip()
            settings.gemini_api_key = gemini.strip()
        if serpapi.strip():
            os.environ["SERPAPI_API_KEY"] = serpapi.strip()
            settings.serpapi_api_key = serpapi.strip()
        if ebay_cert.strip() and "," in ebay_cert:
            app_id, cert_id = [p.strip() for p in ebay_cert.split(",", 1)]
            os.environ["EBAY_APP_ID"] = app_id
            settings.ebay_app_id = app_id
            os.environ["EBAY_CERT_ID"] = cert_id
            settings.ebay_cert_id = cert_id
        st.success("Keys applied for this session. To persist, add them to your .env file.")
        st.rerun()

    st.markdown(
        f"- Gemini: {_mask_status(settings.gemini_api_key)}\n"
        f"- SerpApi: {_mask_status(settings.serpapi_api_key)}\n"
        f"- eBay: {_mask_status(settings.ebay_cert_id)}\n"
        f"- Exchange rates: {'openexchangerates.org' if settings.open_exchange_rates_app_id else 'open.er-api.com (free)'}")

    info_note("**Demo mode**: with no provider keys, research uses simulated listings "
              "clearly marked SIMULATED everywhere in the app.")

    st.markdown("#### Currency")
    c1, c2 = st.columns(2)
    base = c1.selectbox("Comparison currency", ["INR", "USD", "GBP", "AED", "EUR"],
                        index=0, key="pref_currency")
    if c2.button("Refresh exchange rates now"):
        try:
            info = CurrencyProvider().get_rate("USD", base, force_refresh=True)
            st.success(f"1 USD = {info.rate:.4f} {base} (source: {info.source}, "
                       f"{info.fetched_at} UTC)")
        except Exception as exc:
            st.error(f"Rate refresh failed: {type(exc).__name__}.")

    st.markdown("#### Preferred countries")
    codes = st.multiselect(
        "Countries searched by default",
        options=[c.code for c in COUNTRIES.values()],
        format_func=lambda c: f"{c} — {COUNTRIES[c].name} ({COUNTRIES[c].currency})",
        default=[c for c in DEFAULT_COUNTRY_CODES],
        key="pref_countries")

    st.markdown("#### Tracking")
    interval = st.number_input("Default tracking interval (minutes)",
                               min_value=5, value=settings.tracking_interval_minutes, step=5,
                               key="pref_interval")
    if st.button("Save preferences"):
        repository.set_setting("preferred_countries", ",".join(codes))
        repository.set_setting("compare_currency", base)
        repository.set_setting("tracking_interval_minutes", str(int(interval)))
        settings.tracking_interval_minutes = int(interval)
        st.success("Preferences saved.")

    st.markdown("#### Diagnostics")
    try:
        from database.db import db_healthcheck
        st.markdown(f"- Database: {'✅ reachable' if db_healthcheck() else '❌ failed'}")
    except Exception:
        st.markdown("- Database: ❌ failed")
    warn_note("For persistent keys, edit the `.env` file in the project folder "
              "(see `.env.example`). Keys in `.env` are never logged or shown.")
