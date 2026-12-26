"""Business metrics computed from the cleaned sales table.

Every function takes a (possibly filtered) sales DataFrame and the name of the money column to use
(``sales_eur`` or ``sales_gbp``), so the whole dashboard can switch currency in one place.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENT_RULES = [
    ("Champions", "Bought recently and often. Your best customers.", "Reward and keep them: early access, account manager."),
    ("Loyal", "Buy regularly, a little less recently or often than Champions.", "Upsell and cross-sell related products."),
    ("New or promising", "Bought recently but only once or twice so far.", "Follow up quickly to turn a first order into a habit."),
    ("At risk", "Used to buy often but have not ordered for a while.", "Win them back with a personal offer before they leave."),
    ("Hibernating", "Bought rarely and not recently.", "Send low cost reactivation emails and keep spend small."),
    ("Needs attention", "Middle of the pack on recency and frequency.", "Nudge with relevant offers to move them up."),
]
SEGMENT_ORDER = [s[0] for s in SEGMENT_RULES]


def customer_table(sales: pd.DataFrame) -> pd.DataFrame:
    """One row per customer, scored on the FULL dataset (never on filtered data).

    Recency, frequency and monetary value are each scored 1-5 by quintile; the segment comes from R and F.
    """
    as_of = sales["date"].max() + pd.Timedelta(days=1)
    c = sales.groupby("CustomerID").agg(
        first_date=("date", "min"),
        last_date=("date", "max"),
        orders=("InvoiceNo", "nunique"),
        revenue_eur=("sales_eur", "sum"),
        country=("Country", lambda s: s.mode().iat[0]),
    )
    c["first_month"] = c["first_date"].dt.to_period("M").dt.to_timestamp()
    c["recency_days"] = (as_of - c["last_date"]).dt.days
    c["R"] = pd.qcut(c["recency_days"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    c["F"] = pd.qcut(c["orders"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    c["M"] = pd.qcut(c["revenue_eur"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    r, f = c["R"], c["F"]
    c["segment"] = np.select(
        [(r >= 4) & (f >= 4), (r >= 3) & (f >= 3), (r >= 4) & (f <= 2), (r <= 2) & (f >= 3), (r <= 2) & (f <= 2)],
        ["Champions", "Loyal", "New or promising", "At risk", "Hibernating"],
        default="Needs attention",
    )
    return c


def kpis(sales: pd.DataFrame, col: str) -> dict:
    orders = sales["InvoiceNo"].nunique()
    revenue = sales[col].sum()
    return {
        "revenue": revenue,
        "orders": orders,
        "customers": sales["CustomerID"].nunique(),
        "aov": revenue / orders if orders else np.nan,
        "units": sales["Quantity"].sum(),
    }


def monthly(sales: pd.DataFrame, col: str) -> pd.DataFrame:
    m = sales.groupby("month").agg(
        revenue=(col, "sum"),
        revenue_gbp=("sales_gbp", "sum"),
        revenue_eur=("sales_eur", "sum"),
        orders=("InvoiceNo", "nunique"),
        customers=("CustomerID", "nunique"),
    )
    m["aov"] = m["revenue"] / m["orders"]
    return m


def constant_currency(m: pd.DataFrame, fixed_rate: float) -> pd.DataFrame:
    """Euro revenue at a fixed GBP-per-EUR rate, and the gap to actual (the currency effect)."""
    out = m[["revenue_gbp", "revenue_eur"]].copy()
    out["at_fixed_rate"] = out["revenue_gbp"] / fixed_rate
    out["currency_effect"] = out["revenue_eur"] - out["at_fixed_rate"]
    out["effect_share"] = out["currency_effect"] / out["revenue_eur"]
    return out


def new_vs_returning(sales: pd.DataFrame) -> pd.DataFrame:
    active = sales.drop_duplicates(["CustomerID", "month"])
    kind = np.where(active["month"] == active["first_month"], "New", "Returning")
    return active.assign(kind=kind).groupby(["month", "kind"]).size().unstack(fill_value=0).reindex(columns=["New", "Returning"], fill_value=0)


def cohort_retention(sales: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Share of each first-purchase cohort active N months later, and cohort sizes."""
    active = sales.drop_duplicates(["CustomerID", "month"])[["CustomerID", "month", "first_month"]]
    active = active.assign(age=((active["month"].dt.year - active["first_month"].dt.year) * 12
                                + active["month"].dt.month - active["first_month"].dt.month))
    counts = active.groupby(["first_month", "age"])["CustomerID"].nunique().unstack()
    if 0 not in counts.columns:
        return pd.DataFrame(), pd.Series(dtype=float)
    sizes = counts[0]
    return counts.div(sizes, axis=0), sizes


def pareto(sales: pd.DataFrame, col: str, by: str = "StockCode") -> pd.DataFrame:
    rev = sales.groupby(by)[col].sum().sort_values(ascending=False).to_frame("revenue")
    total = rev["revenue"].sum()
    rev["cum_share"] = rev["revenue"].cumsum() / total if total else 0
    rev["item_share"] = np.arange(1, len(rev) + 1) / max(len(rev), 1)
    return rev


def share_for(p: pd.DataFrame, target: float = 0.8) -> float:
    """Share of items needed to reach ``target`` of revenue."""
    if p.empty:
        return np.nan
    return float(p.loc[p["cum_share"] >= target, "item_share"].iloc[0]) if (p["cum_share"] >= target).any() else 1.0


def by_country(sales: pd.DataFrame, col: str) -> pd.DataFrame:
    g = sales.groupby("Country").agg(revenue=(col, "sum"), orders=("InvoiceNo", "nunique"), customers=("CustomerID", "nunique"))
    top_account = sales.groupby(["Country", "CustomerID"])[col].sum().groupby("Country").max()
    g["revenue_per_customer"] = g["revenue"] / g["customers"]
    g["aov"] = g["revenue"] / g["orders"]
    g["largest_account_share"] = top_account / g["revenue"]
    g["share_of_total"] = g["revenue"] / g["revenue"].sum()
    return g.sort_values("revenue", ascending=False)


WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def weekday_hour(sales: pd.DataFrame, col: str) -> pd.DataFrame:
    t = sales.pivot_table(index="weekday", columns="hour", values=col, aggfunc="sum", fill_value=0)
    return t.reindex([d for d in WEEKDAYS if d in t.index])
