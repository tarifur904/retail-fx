"""Business metrics built on the cleaned sales table (one row per invoice line, with sales_gbp and sales_eur)."""
from __future__ import annotations

import pandas as pd


def monthly_summary(sales: pd.DataFrame) -> pd.DataFrame:
    """Revenue, orders, customers and average order value per month."""
    m = sales.assign(month=sales["date"].dt.to_period("M"))
    out = m.groupby("month").agg(
        revenue_gbp=("sales_gbp", "sum"),
        revenue_eur=("sales_eur", "sum"),
        orders=("InvoiceNo", "nunique"),
        customers=("CustomerID", "nunique"),
        avg_rate=("gbp_per_eur", "mean"),
    )
    out["aov_eur"] = out["revenue_eur"] / out["orders"]
    return out


def currency_effect(monthly: pd.DataFrame) -> pd.DataFrame:
    """Split each month's euro revenue into 'sales at a fixed rate' and 'currency effect'.

    Constant-currency revenue converts every month's pounds at the same rate (the 12-month average),
    so changes in it come only from selling more or less. The currency effect is what is left over.
    """
    fixed_rate = (monthly["revenue_gbp"].sum() / monthly["revenue_eur"].sum())
    out = monthly[["revenue_gbp", "revenue_eur", "avg_rate"]].copy()
    out["revenue_eur_constant"] = out["revenue_gbp"] / fixed_rate
    out["fx_effect_eur"] = out["revenue_eur"] - out["revenue_eur_constant"]
    out.attrs["fixed_rate"] = fixed_rate
    return out


def first_purchase_month(sales: pd.DataFrame) -> pd.Series:
    return sales.groupby("CustomerID")["date"].min().dt.to_period("M").rename("cohort")


def new_vs_returning(sales: pd.DataFrame) -> pd.DataFrame:
    """Customers per month split into first-time buyers and returning buyers (within this data)."""
    cohort = first_purchase_month(sales)
    m = sales.assign(month=sales["date"].dt.to_period("M")).join(cohort, on="CustomerID")
    active = m.drop_duplicates(["CustomerID", "month"])
    active = active.assign(kind=(active["month"] == active["cohort"]).map({True: "New", False: "Returning"}))
    return active.groupby(["month", "kind"]).size().unstack(fill_value=0)


def cohort_retention(sales: pd.DataFrame) -> pd.DataFrame:
    """Share of each first-purchase cohort that bought again N months later."""
    cohort = first_purchase_month(sales)
    m = sales.assign(month=sales["date"].dt.to_period("M")).join(cohort, on="CustomerID")
    m = m.drop_duplicates(["CustomerID", "month"])
    m["months_since_first"] = (m["month"] - m["cohort"]).apply(lambda x: x.n)
    counts = m.groupby(["cohort", "months_since_first"])["CustomerID"].nunique().unstack()
    return counts.div(counts[0], axis=0)


RFM_SEGMENTS = [
    ("Champions", lambda r, f, m: (r >= 4) & (f >= 4)),
    ("Loyal", lambda r, f, m: (r >= 3) & (f >= 3)),
    ("New or promising", lambda r, f, m: (r >= 4) & (f <= 2)),
    ("At risk", lambda r, f, m: (r <= 2) & (f >= 3)),
    ("Hibernating", lambda r, f, m: (r <= 2) & (f <= 2)),
]


def rfm(sales: pd.DataFrame, as_of: str = "2011-12-01") -> pd.DataFrame:
    """Recency, frequency and monetary value per customer, scored 1-5 by quintile, plus a segment name."""
    as_of = pd.Timestamp(as_of)
    g = sales.groupby("CustomerID").agg(
        last_purchase=("date", "max"),
        orders=("InvoiceNo", "nunique"),
        revenue_eur=("sales_eur", "sum"),
    )
    g["recency_days"] = (as_of - g["last_purchase"]).dt.days
    # rank first so ties do not break the quintile edges
    g["R"] = pd.qcut(g["recency_days"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    g["F"] = pd.qcut(g["orders"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    g["M"] = pd.qcut(g["revenue_eur"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    g["segment"] = "Needs attention"
    for name, rule in reversed(RFM_SEGMENTS):
        g.loc[rule(g["R"], g["F"], g["M"]), "segment"] = name
    return g


def pareto(sales: pd.DataFrame, by: str = "StockCode") -> pd.DataFrame:
    """Items sorted by revenue with cumulative share, for the 80/20 check."""
    rev = sales.groupby(by)["sales_eur"].sum().sort_values(ascending=False).to_frame("revenue_eur")
    rev["cum_share"] = rev["revenue_eur"].cumsum() / rev["revenue_eur"].sum()
    rev["item_share"] = range(1, len(rev) + 1)
    rev["item_share"] = rev["item_share"] / len(rev)
    return rev


def weekday_hour(sales: pd.DataFrame) -> pd.DataFrame:
    """Euro revenue by weekday (rows) and hour of day (columns)."""
    t = sales.assign(weekday=sales["InvoiceDate"].dt.day_name(), hour=sales["InvoiceDate"].dt.hour)
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    table = t.pivot_table(index="weekday", columns="hour", values="sales_eur", aggfunc="sum", fill_value=0)
    return table.reindex([d for d in order if d in table.index])
