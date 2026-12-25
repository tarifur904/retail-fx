"""Load the cleaned dataset once and add the helper columns every page uses."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from . import metrics

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "sales_clean.parquet"

ISO3 = {
    "Australia": "AUS", "Austria": "AUT", "Bahrain": "BHR", "Belgium": "BEL", "Brazil": "BRA", "Canada": "CAN",
    "Channel Islands": "JEY", "Cyprus": "CYP", "Czech Republic": "CZE", "Denmark": "DNK", "Finland": "FIN",
    "France": "FRA", "Germany": "DEU", "Greece": "GRC", "Iceland": "ISL", "Ireland": "IRL", "Israel": "ISR",
    "Italy": "ITA", "Japan": "JPN", "Lebanon": "LBN", "Lithuania": "LTU", "Malta": "MLT", "Netherlands": "NLD",
    "Norway": "NOR", "Poland": "POL", "Portugal": "PRT", "Saudi Arabia": "SAU", "Singapore": "SGP",
    "South Africa": "ZAF", "Spain": "ESP", "Sweden": "SWE", "Switzerland": "CHE", "United Arab Emirates": "ARE",
    "United Kingdom": "GBR", "United States": "USA",
}


@st.cache_data(show_spinner="Loading sales data…")
def load_sales() -> pd.DataFrame:
    df = pd.read_parquet(DATA_FILE)
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    df["region"] = np.where(df["Country"].eq("United Kingdom"), "UK", "International")
    df["weekday"] = df["InvoiceDate"].dt.day_name()
    df["hour"] = df["InvoiceDate"].dt.hour
    names = df.groupby("StockCode")["Description"].agg(lambda s: s.mode().iat[0]).str.title()
    df["product"] = df["StockCode"].map(names)
    customers = metrics.customer_table(df)
    df = df.join(customers[["first_month", "segment"]], on="CustomerID")
    return df


@st.cache_data
def load_customers() -> pd.DataFrame:
    return metrics.customer_table(load_sales())


@st.cache_data
def year_average_rate() -> float:
    df = load_sales()
    return float(df["sales_gbp"].sum() / df["sales_eur"].sum())


@st.cache_data
def raw_file_bytes() -> bytes:
    return DATA_FILE.read_bytes()
