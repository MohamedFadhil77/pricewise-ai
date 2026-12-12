"""Design system: dark navy dashboard theme + shared Streamlit helpers."""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
:root {
  --bg: #0e1524;
  --bg-alt: #131c30;
  --card: #182338;
  --card-border: #243352;
  --accent: #4f8cff;
  --accent-2: #38c9a8;
  --warn: #f0b429;
  --danger: #ef5b5b;
  --text: #e6ecf7;
  --text-dim: #93a1bb;
}
.stApp { background: var(--bg); color: var(--text); }
#MainMenu, footer, header { visibility: hidden; }

h1, h2, h3, h4 { color: var(--text); font-weight: 600; }
h1 { letter-spacing: -0.5px; }

div[data-testid="stMarkdownContainer"] p, div[data-testid="stMarkdownContainer"] li {
  color: var(--text);
}

.pw-card {
  background: var(--card);
  border: 1px solid var(--card-border);
  border-radius: 14px;
  padding: 18px 20px;
  margin-bottom: 12px;
}
.pw-hero {
  background: linear-gradient(135deg, #16223c 0%, #101a2e 60%, #0e1524 100%);
  border: 1px solid var(--card-border);
  border-radius: 16px;
  padding: 28px 30px;
  margin-bottom: 18px;
}
.pw-kpi {
  background: var(--card);
  border: 1px solid var(--card-border);
  border-radius: 14px;
  padding: 16px;
  text-align: center;
}
.pw-kpi .pw-kpi-value { font-size: 1.9rem; font-weight: 700; color: var(--accent); }
.pw-kpi .pw-kpi-label { font-size: 0.85rem; color: var(--text-dim); }

.badge {
  display: inline-block; padding: 2px 10px; border-radius: 999px;
  font-size: 0.75rem; font-weight: 600; margin-right: 6px;
}
.badge-live { background: rgba(56,201,168,.15); color: var(--accent-2); }
.badge-demo { background: rgba(240,180,41,.15); color: var(--warn); }
.badge-error { background: rgba(239,91,91,.15); color: var(--danger); }

.pw-note {
  background: rgba(79,140,255,.08);
  border-left: 3px solid var(--accent);
  border-radius: 8px; padding: 10px 14px; margin: 8px 0;
  color: var(--text);
}
.pw-warn-note {
  background: rgba(240,180,41,.08);
  border-left: 3px solid var(--warn);
  border-radius: 8px; padding: 10px 14px; margin: 8px 0;
  color: var(--text);
}

div[data-testid="stDataFrame"] {
  border: 1px solid var(--card-border);
  border-radius: 12px;
  overflow: hidden;
}
div[data-testid="stMetric"] {
  background: var(--card);
  border: 1px solid var(--card-border);
  border-radius: 12px;
  padding: 14px;
}
.stTabs [data-baseweb="tab-list"] { gap: 4px; }
.stTabs [data-baseweb="tab"] {
  background: var(--bg-alt); border-radius: 10px 10px 0 0;
  color: var(--text-dim); font-weight: 500;
}
.stTabs [aria-selected="true"] { color: var(--accent) !important; }
</style>
"""


def apply_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str = "") -> None:
    st.markdown(
        f'<div class="pw-hero"><h1 style="margin-bottom:4px">{title}</h1>'
        f'<p style="color:var(--text-dim);margin:0">{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def kpi_row(items: list[tuple[str, str]]) -> None:
    cols = st.columns(len(items))
    for col, (value, label) in zip(cols, items):
        col.markdown(
            f'<div class="pw-kpi"><div class="pw-kpi-value">{value}</div>'
            f'<div class="pw-kpi-label">{label}</div></div>',
            unsafe_allow_html=True,
        )


def price_badge(is_demo: bool) -> str:
    if is_demo:
        return '<span class="badge badge-demo">SIMULATED</span>'
    return '<span class="badge badge-live">LIVE</span>'


def warn_note(text: str) -> None:
    st.markdown(f'<div class="pw-warn-note">{text}</div>', unsafe_allow_html=True)


def info_note(text: str) -> None:
    st.markdown(f'<div class="pw-note">{text}</div>', unsafe_allow_html=True)
