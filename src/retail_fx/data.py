"""Download the two public datasets and load them as raw DataFrames.

Both sources are public and need no login:
- Online Retail (UCI Machine Learning Repository, CC BY 4.0): one UK retailer's transactions, Dec 2010 to Dec 2011.
- Euro foreign exchange reference rates (European Central Bank): daily rates since 1999.

Raw files are cached in ``data/``; the Excel file is also cached as Parquet because reading
540k rows from Excel takes about a minute.
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd

RETAIL_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
FX_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        urlretrieve(url, dest)
    return dest


def load_raw_sales(data_dir: Path | str = "data") -> pd.DataFrame:
    """Return the raw sales table exactly as published (all 541,909 invoice lines)."""
    data_dir = Path(data_dir)
    cache = data_dir / "raw_sales.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    zip_path = _download(RETAIL_URL, data_dir / "online_retail.zip")
    with zipfile.ZipFile(zip_path) as zf, zf.open("Online Retail.xlsx") as fh:
        sales = pd.read_excel(fh, dtype={"InvoiceNo": str, "StockCode": str, "Description": str})
    sales.to_parquet(cache, index=False)
    return sales


def load_raw_fx(data_dir: Path | str = "data") -> pd.DataFrame:
    """Return the raw ECB table: one row per date, one column per currency (units per 1 EUR)."""
    data_dir = Path(data_dir)
    zip_path = _download(FX_URL, data_dir / "eurofxref-hist.zip")
    return pd.read_csv(zip_path, na_values=["N/A"])
