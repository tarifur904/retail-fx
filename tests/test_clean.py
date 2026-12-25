"""Unit tests for the cleaning rules, on small hand-made tables (no download needed)."""
import pandas as pd
import pytest

from retail_fx import clean


def lines(rows):
    cols = ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country"]
    df = pd.DataFrame(rows, columns=cols)
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


def test_fully_cancelled_pairs_sale_with_later_matching_cancellation():
    df = lines([
        ["1", "A", "jar", 100, "2011-01-18 10:00", 1.0, 1.0, "United Kingdom"],
        ["C2", "A", "jar", -100, "2011-01-18 10:15", 1.0, 1.0, "United Kingdom"],
        ["3", "B", "mug", 5, "2011-01-19 10:00", 2.0, 1.0, "United Kingdom"],
    ])
    assert sorted(clean.fully_cancelled(df)) == [0, 1]


def test_fully_cancelled_ignores_partial_returns_and_earlier_cancellations():
    df = lines([
        ["1", "A", "jar", 100, "2011-01-18 10:00", 1.0, 1.0, "UK"],
        ["C2", "A", "jar", -40, "2011-01-18 10:15", 1.0, 1.0, "UK"],   # partial return
        ["C3", "B", "mug", -5, "2011-01-01 10:00", 2.0, 1.0, "UK"],    # cancellation before the sale
        ["4", "B", "mug", 5, "2011-01-19 10:00", 2.0, 1.0, "UK"],
    ])
    assert len(clean.fully_cancelled(df)) == 0


def test_service_codes():
    codes = pd.Series(["POST", "DOT", "gift_0001_20", "85123A", "DCGSSGIRL", "M"])
    assert clean.is_service_code(codes).tolist() == [True, True, True, False, False, True]


def test_clean_sales_applies_every_rule():
    df = lines([
        ["1", "A", " jar ", 2, "2011-01-10 10:00", 1.5, 7.0, "EIRE"],
        ["1", "A", " jar ", 2, "2011-01-10 10:00", 1.5, 7.0, "EIRE"],       # exact duplicate
        ["2", "B", "mug", 1, "2011-01-10 11:00", 2.0, None, "United Kingdom"],  # no customer
        ["C3", "A", "jar", -1, "2011-01-11 10:00", 1.5, 7.0, "EIRE"],       # partial return
        ["4", "POST", "postage", 1, "2011-01-10 10:00", 18.0, 7.0, "EIRE"],  # not a product
        ["5", "B", "mug", 1, "2011-12-05 10:00", 2.0, 7.0, "EIRE"],         # incomplete December
        ["6", "B", "mug", 0, "2011-01-10 10:00", 2.0, 7.0, "EIRE"],         # zero quantity
    ])
    sales, returns, funnel = clean.clean_sales(df)
    assert len(sales) == 1
    row = sales.iloc[0]
    assert row["Description"] == "jar" and row["Country"] == "Ireland" and row["CustomerID"] == "7"
    assert len(returns) == 1
    assert funnel["rows_left"].iloc[-1] == 1
    assert funnel["rows_removed"].iloc[1:].sum() == len(df) - 1


def test_add_eur_keeps_row_count_and_converts():
    sales = pd.DataFrame({"date": pd.to_datetime(["2011-01-01", "2011-01-02"]), "sales_gbp": [8.4, 4.2]})
    rates = pd.DataFrame({"date": pd.to_datetime(["2011-01-01", "2011-01-02"]), "gbp_per_eur": [0.84, 0.84]})
    out = clean.add_eur(sales, rates)
    assert len(out) == 2
    assert out["sales_eur"].tolist() == pytest.approx([10.0, 5.0])


def test_daily_rate_fills_weekends_with_last_rate():
    fx = pd.DataFrame({"date": pd.to_datetime(["2011-01-07", "2011-01-10"]), "currency": "GBP", "units_per_eur": [0.85, 0.86]})
    daily = clean.daily_rate(fx)
    assert len(daily) == 4
    assert daily.set_index("date").loc["2011-01-09", "gbp_per_eur"] == 0.85
