"""Cleaning rules for the retail and exchange-rate data.

Every rule is a small, named step so the notebook can explain it and the tests can check it.
``clean_sales`` also returns a funnel: how many rows each rule removed, and the revenue they carried.
"""
from __future__ import annotations

import pandas as pd

# Stock codes that are not merchandise: shipping, fees, manual adjustments, discounts, samples, vouchers.
SERVICE_CODES = {
    "POST": "Postage",
    "DOT": "Dotcom postage",
    "C2": "Carriage",
    "M": "Manual adjustment",
    "m": "Manual adjustment",
    "D": "Discount",
    "S": "Samples",
    "B": "Bad debt adjustment",
    "BANK CHARGES": "Bank charges",
    "AMAZONFEE": "Amazon fee",
    "CRUK": "CRUK commission",
    "PADS": "Pads to match all cushions",
}
GIFT_VOUCHER_PREFIX = "gift_"

COUNTRY_FIXES = {
    "EIRE": "Ireland",
    "RSA": "South Africa",
    "USA": "United States",
    "Unspecified": "Unknown",
    "European Community": "Unknown (EU)",
}

FIRST_MONTH = "2010-12-01"
END_EXCLUSIVE = "2011-12-01"  # the data stops on 9 Dec 2011, so December 2011 is incomplete


def is_service_code(stock_code: pd.Series) -> pd.Series:
    """True for invoice lines that are fees, postage or adjustments rather than products."""
    return stock_code.isin(SERVICE_CODES.keys()) | stock_code.str.startswith(GIFT_VOUCHER_PREFIX)


def fully_cancelled(df: pd.DataFrame) -> pd.Index:
    """Index of sale lines and cancellation lines that cancel each other out exactly.

    A sale is matched to a cancellation with the same customer, product and quantity that happened
    at the same time or later. Repeated pairs are matched in date order (first sale with first cancellation).
    Both lines of every matched pair are returned, so removing them leaves net sales unchanged.
    """
    key = ["CustomerID", "StockCode", "units"]
    is_cancel = df["InvoiceNo"].str.startswith("C")
    sales = df.loc[~is_cancel & (df["Quantity"] > 0)].assign(units=lambda d: d["Quantity"])
    cancels = df.loc[is_cancel & (df["Quantity"] < 0)].assign(units=lambda d: -d["Quantity"])
    sales = sales.sort_values("InvoiceDate").assign(occ=lambda d: d.groupby(key).cumcount())
    cancels = cancels.sort_values("InvoiceDate").assign(occ=lambda d: d.groupby(key).cumcount())
    pairs = sales.reset_index().merge(cancels.reset_index(), on=key + ["occ"], suffixes=("_sale", "_cancel"))
    pairs = pairs.loc[pairs["InvoiceDate_cancel"] >= pairs["InvoiceDate_sale"]]
    return pd.Index(pairs["index_sale"]).append(pd.Index(pairs["index_cancel"]))


def add_line_value(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(sales_gbp=df["Quantity"] * df["UnitPrice"])


def clean_sales(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Apply the cleaning rules in order.

    Returns ``(clean, returns, funnel)``:
    - ``clean``: positive product sales from identified customers in the 12 complete months.
    - ``returns``: cancelled invoice lines from identified customers, kept for the net-sales comparison.
    - ``funnel``: one row per rule with rows and GBP value removed.
    """
    df = add_line_value(raw.copy())
    steps = []

    def record(label: str, why: str, before: pd.DataFrame, after: pd.DataFrame) -> None:
        removed = before.loc[~before.index.isin(after.index)]
        steps.append({
            "step": label,
            "why": why,
            "rows_removed": len(removed),
            "value_removed_gbp": removed["sales_gbp"].sum(),
            "rows_left": len(after),
        })

    steps.append({"step": "Raw data", "why": "As published", "rows_removed": 0,
                  "value_removed_gbp": 0.0, "rows_left": len(df)})

    after = df.loc[~df.duplicated()]
    record("Exact duplicate lines", "Same invoice, product, quantity, time and price: entered twice", df, after)
    df = after

    after = df.loc[df["CustomerID"].notna()]
    record("Missing customer ID", "Cannot be tied to a customer, so out of scope for customer analysis", df, after)
    df = after

    reversed_idx = fully_cancelled(df)
    after = df.drop(index=reversed_idx)
    record("Orders cancelled in full", "A sale and a later cancellation of the same customer, product and quantity: never really sold", df, after)
    df = after

    is_cancel = df["InvoiceNo"].str.startswith("C")
    returns = df.loc[is_cancel].copy()
    after = df.loc[~is_cancel & ~df["InvoiceNo"].str.startswith("A")]
    record("Cancellations and adjustments", "Invoices starting with C (returns) or A (bad-debt adjustments); returns kept separately", df, after)
    df = after

    after = df.loc[(df["Quantity"] > 0) & (df["UnitPrice"] > 0)]
    record("Zero or negative quantity or price", "Free items and corrections, not sales", df, after)
    df = after

    after = df.loc[~is_service_code(df["StockCode"])]
    record("Postage, fees and adjustments", "Stock codes such as POST, DOT, M, BANK CHARGES: not products", df, after)
    df = after

    in_window = (df["InvoiceDate"] >= FIRST_MONTH) & (df["InvoiceDate"] < END_EXCLUSIVE)
    after = df.loc[in_window]
    record("Incomplete December 2011", "Data stops on 9 Dec 2011; keep 12 complete months", df, after)
    df = after

    clean = df.copy()
    clean["Description"] = clean["Description"].str.strip()
    clean["Country"] = clean["Country"].replace(COUNTRY_FIXES)
    clean["CustomerID"] = clean["CustomerID"].astype("int64").astype(str)
    clean["date"] = clean["InvoiceDate"].dt.normalize()

    returns = returns.loc[(returns["InvoiceDate"] >= FIRST_MONTH) & (returns["InvoiceDate"] < END_EXCLUSIVE)]
    returns = returns.loc[~is_service_code(returns["StockCode"])].copy()
    returns["Country"] = returns["Country"].replace(COUNTRY_FIXES)
    returns["date"] = returns["InvoiceDate"].dt.normalize()

    funnel = pd.DataFrame(steps)
    funnel["share_of_raw_rows"] = funnel["rows_removed"] / len(raw)
    return clean.reset_index(drop=True), returns.reset_index(drop=True), funnel


def tidy_fx(raw_fx: pd.DataFrame) -> pd.DataFrame:
    """Reshape the ECB table from wide (one column per currency) to long (one row per date and currency)."""
    fx = raw_fx.drop(columns=[c for c in raw_fx.columns if c.startswith("Unnamed")])
    long = fx.melt(id_vars="Date", var_name="currency", value_name="units_per_eur")
    long["date"] = pd.to_datetime(long["Date"])
    long = long.drop(columns="Date").dropna(subset=["units_per_eur"])
    return long.sort_values(["currency", "date"]).reset_index(drop=True)


def daily_rate(fx_long: pd.DataFrame, currency: str = "GBP") -> pd.DataFrame:
    """One rate for every calendar day: weekends and holidays carry the last published rate forward."""
    rates = fx_long.loc[fx_long["currency"] == currency, ["date", "units_per_eur"]]
    daily = rates.set_index("date").resample("D").ffill().reset_index()
    return daily.rename(columns={"units_per_eur": f"{currency.lower()}_per_eur"})


def add_eur(sales: pd.DataFrame, gbp_daily: pd.DataFrame) -> pd.DataFrame:
    """Attach the day's GBP-per-EUR rate to every line and convert the line value to euros."""
    merged = sales.merge(gbp_daily, on="date", how="left", validate="many_to_one")
    merged["sales_eur"] = merged["sales_gbp"] / merged["gbp_per_eur"]
    return merged
