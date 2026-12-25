"""Small building blocks that keep every page consistent and easy to read."""
from __future__ import annotations

import math
import re

import streamlit as st


def money(value: float, sym: str, decimals: int | None = None) -> str:
    """€1.23M, €456k, €78 — short and readable."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    sign = "−" if value < 0 else ""
    v = abs(value)
    if v >= 1e6:
        return f"{sign}{sym}{v / 1e6:,.{2 if decimals is None else decimals}f}M"
    if v >= 1e4:
        return f"{sign}{sym}{v / 1e3:,.{0 if decimals is None else decimals}f}k"
    return f"{sign}{sym}{v:,.{0 if decimals is None else decimals}f}"


def number(value: float) -> str:
    return f"{value:,.0f}"


def pct(value: float, decimals: int = 0) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return f"{value:.{decimals}%}"


def page_header(title: str, intro: str) -> None:
    st.title(title)
    st.markdown(f"<p class='lede'>{intro}</p>", unsafe_allow_html=True)


def _bold(text: str) -> str:
    """Turn **markdown bold** into <b> tags, since markdown is not rendered inside raw HTML."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def takeaways(lines: list[str], title: str = "What this means") -> None:
    """Plain-language summary of the current view. Lines update with the filters."""
    lines = [l for l in lines if l]
    if not lines:
        return
    body = "".join(f"<li>{_bold(l)}</li>" for l in lines)
    st.markdown(f"<div class='takeaway'><div class='takeaway-title'>💡 {title}</div><ul>{body}</ul></div>",
                unsafe_allow_html=True)


def explain(text: str) -> None:
    """One-line 'how to read this' caption under a chart."""
    st.caption(f"ⓘ {text}")


def tech(md: str, title: str = "For technical reviewers: how this is calculated") -> None:
    with st.expander(f"🔧 {title}"):
        st.markdown(md)


def need_rows(df, what: str = "these filters") -> None:
    """Stop the page with a friendly message when filters leave no data."""
    if df.empty:
        st.warning(f"No sales match {what}. Try widening the date range or clearing the country and segment filters in the sidebar.")
        st.stop()


def small_sample(n: int, threshold: int = 30, what: str = "customers") -> None:
    if 0 < n < threshold:
        st.info(f"Only {n} {what} match these filters, so percentages below can swing a lot. Treat them as indicative.")


CSS = """
<style>
.lede {font-size: 1.08rem; color: #43536a; max-width: 62ch; margin-top: -0.4rem;}
.takeaway {border-left: 4px solid #d9a441; background: #fbf6ea; padding: 0.8rem 1rem 0.4rem; border-radius: 4px; margin: 0.4rem 0 1rem;}
.takeaway-title {font-weight: 700; color: #14243a; margin-bottom: 0.2rem;}
.takeaway ul {margin: 0.2rem 0 0.4rem 1.1rem; padding: 0;}
.takeaway li {margin-bottom: 0.25rem; color: #25354b;}
.filter-summary {font-size: 0.86rem; color: #43536a; background: #eef2f7; border-radius: 6px; padding: 0.5rem 0.7rem; margin: 0.4rem 0;}
[data-testid="stMetric"] {background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 0.7rem 0.9rem;}
[data-testid="stMetricLabel"] p {font-weight: 600;}
h1 {color: #14243a; letter-spacing: -0.02em;}
h2, h3 {color: #14243a;}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
