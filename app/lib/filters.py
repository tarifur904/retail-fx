"""Sidebar filters shared by every page, kept in the URL so a filtered view can be shared as a link."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from . import metrics

REGIONS = ["All", "UK", "International"]
CURRENCIES = ["€ Euro", "£ Pound"]
QUICK = ["Full year", "Last 6 months", "Last 3 months"]


@dataclass
class Ctx:
    full: pd.DataFrame          # every clean sales line
    df: pd.DataFrame            # lines matching all filters
    prev: pd.DataFrame | None   # same filters, the equally long period just before (None if no earlier data)
    col: str                    # money column: sales_eur or sales_gbp
    sym: str                    # € or £
    months: list[pd.Timestamp]  # selected months
    summary: str                # one-line description of the filters
    compare_label: str          # e.g. "vs previous 3 months"


def _label(m: pd.Timestamp) -> str:
    return m.strftime("%b %Y")


def _defaults(labels: list[str]) -> dict:
    # `_range` holds the chosen months. The slider widget gets a fresh key whenever `_range` is set from
    # outside (quick range, reset, link), because a range slider must be created with a tuple value.
    return {"_range": (labels[0], labels[-1]), "region": "All", "countries": [], "segments": [],
            "currency": CURRENCIES[0], "quick": None}


def _set_range(value: tuple[str, str]) -> None:
    st.session_state["_range"] = value
    st.session_state["_range_ver"] = st.session_state.get("_range_ver", 0) + 1


def _apply_quick(labels: list[str]) -> None:
    q = st.session_state.get("quick")
    n = {"Full year": len(labels), "Last 6 months": 6, "Last 3 months": 3}.get(q)
    if n:
        _set_range((labels[-n], labels[-1]))


def _slider_moved(key: str) -> None:
    st.session_state["_range"] = tuple(st.session_state[key])
    st.session_state["quick"] = None


def _reset(labels: list[str]) -> None:
    for k, v in _defaults(labels).items():
        if k == "_range":
            _set_range(v)
        else:
            st.session_state[k] = v


def _from_url(labels: list[str]) -> None:
    """Read filters from the link once, when the session starts."""
    if st.session_state.get("_filters_ready"):
        return
    d = _defaults(labels)
    q = st.query_params
    start, end = q.get("from"), q.get("to")
    if start in labels and end in labels and labels.index(start) <= labels.index(end):
        d["_range"] = (start, end)
    if q.get("region") in REGIONS:
        d["region"] = q.get("region")
    if q.get("currency") == "GBP":
        d["currency"] = CURRENCIES[1]
    if q.get("countries"):
        d["countries"] = q.get("countries").split("|")
    if q.get("segments"):
        d["segments"] = [s for s in q.get("segments").split("|") if s in metrics.SEGMENT_ORDER]
    for k, v in d.items():
        st.session_state.setdefault(k, v)
    st.session_state["_filters_ready"] = True


def _to_url(labels: list[str]) -> None:
    s = st.session_state
    params = {}
    if tuple(s["_range"]) != (labels[0], labels[-1]):
        params["from"], params["to"] = s["_range"]
    if s["region"] not in (None, "All"):
        params["region"] = s["region"]
    if s["currency"] == CURRENCIES[1]:
        params["currency"] = "GBP"
    if s["countries"]:
        params["countries"] = "|".join(s["countries"])
    if s["segments"]:
        params["segments"] = "|".join(s["segments"])
    if dict(st.query_params) != params:
        st.query_params.from_dict(params)


def _filter(full: pd.DataFrame, months, region, countries, segments) -> pd.DataFrame:
    mask = full["month"].isin(months)
    if region in ("UK", "International"):
        mask &= full["region"].eq(region)
    if countries:
        mask &= full["Country"].isin(countries)
    if segments:
        mask &= full["segment"].isin(segments)
    return full.loc[mask]


def sidebar(full: pd.DataFrame) -> Ctx:
    months = sorted(full["month"].unique())
    labels = [_label(pd.Timestamp(m)) for m in months]
    _from_url(labels)
    s = st.session_state
    sb = st.sidebar

    sb.markdown("### Filters")
    sb.caption("Every page uses these. Changes apply instantly.")
    sb.pills("Quick range", QUICK, key="quick", on_change=_apply_quick, args=(labels,),
             help="Jump to a common period. You can fine-tune it with the slider below.")
    slider_key = f"range_{s.get('_range_ver', 0)}"
    sb.select_slider("Months", options=labels, value=tuple(s["_range"]), key=slider_key,
                     on_change=_slider_moved, args=(slider_key,),
                     help="Drag either end to choose the first and last month to include.")
    sb.segmented_control("Region", REGIONS, key="region",
                         help="UK customers, customers abroad, or both.")
    region = s["region"] or "All"

    pool = full if region == "All" else full.loc[full["region"].eq(region)]
    revenue_by_country = pool.groupby("Country")["sales_eur"].sum().sort_values(ascending=False)
    options = list(revenue_by_country.index)
    s["countries"] = [c for c in s["countries"] if c in options]
    sb.multiselect("Countries", options, key="countries", placeholder="All countries",
                   format_func=lambda c: f"{c}  ·  €{revenue_by_country[c] / 1e3:,.0f}k",
                   disabled=(region == "UK"),
                   help="Leave empty for all countries. Listed from largest to smallest by revenue.")
    sb.multiselect("Customer segment", metrics.SEGMENT_ORDER, key="segments", placeholder="All customers",
                   help="Groups of customers by how recently and how often they buy. See the Customers page or the Glossary.")
    sb.segmented_control("Show money in", CURRENCIES, key="currency",
                         help="Sales were made in pounds. Euro values use the European Central Bank rate for each day.")
    currency = s["currency"] or CURRENCIES[0]
    sb.button("Reset all filters", on_click=_reset, args=(labels,), width="stretch")

    i0, i1 = labels.index(s["_range"][0]), labels.index(s["_range"][1])
    if i0 > i1:
        i0, i1 = i1, i0
    sel = [pd.Timestamp(m) for m in months[i0:i1 + 1]]
    df = _filter(full, sel, region, s["countries"], s["segments"])

    n = len(sel)
    prev = None
    compare_label = ""
    if i0 - n >= 0:
        prev_months = [pd.Timestamp(m) for m in months[i0 - n:i0]]
        prev = _filter(full, prev_months, region, s["countries"], s["segments"])
        compare_label = f"vs previous {n} month{'s' if n > 1 else ''}"

    period = labels[i0] if n == 1 else f"{labels[i0]} – {labels[i1]}"
    parts = [period,
             "all regions" if region == "All" else region,
             ", ".join(s["countries"]) if s["countries"] else "all countries",
             ", ".join(s["segments"]) if s["segments"] else "all customers",
             "euros" if currency.startswith("€") else "pounds"]
    summary = " · ".join(parts)
    sb.markdown(f"<div class='filter-summary'><b>Showing:</b> {summary}<br>"
                f"{len(df):,} of {len(full):,} sales lines</div>", unsafe_allow_html=True)
    sb.caption("🔗 The page address updates with your filters, so you can copy it to share this exact view.")
    _to_url(labels)

    col, sym = ("sales_eur", "€") if currency.startswith("€") else ("sales_gbp", "£")
    return Ctx(full=full, df=df, prev=prev, col=col, sym=sym, months=sel, summary=summary, compare_label=compare_label)


def ctx() -> Ctx:
    return st.session_state["_ctx"]
