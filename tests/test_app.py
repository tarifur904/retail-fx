"""Smoke tests: every dashboard page renders without errors, with default and narrow filters.

Run:  uv run pytest tests/test_app.py
"""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
TITLES = {
    "views/summary.py": "Summary & actions", "views/performance.py": "Sales performance",
    "views/currency.py": "Revenue & currency", "views/markets.py": "Markets", "views/customers.py": "Customers",
    "views/products.py": "Products", "views/explore.py": "Explore", "views/about.py": "About the data & glossary",
}
PAGES = list(TITLES)


def run(page=None, **state):
    at = AppTest.from_file(str(APP), default_timeout=120)
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    if page:
        at.switch_page(page).run()
        # make sure we really reached the page, so a failed switch can't pass silently
        assert at.title and at.title[0].value == TITLES[page], f"expected {TITLES[page]!r}, got {[t.value for t in at.title]}"
    return at


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_with_defaults(page):
    at = run(page)
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_for_one_small_country(page):
    at = run(page, _filters_ready=True, _range=("Sep 2011", "Nov 2011"), region="International", countries=["Iceland"],
             segments=[], currency="£ Pound", quick=None)
    assert not at.exception, [e.value for e in at.exception]


def test_kpis_match_the_dataset():
    at = run("views/performance.py")
    df = pd.read_parquet(APP.parent / "data" / "sales_clean.parquet")
    revenue = next(m for m in at.metric if m.label == "Revenue").value
    assert revenue == f"€{df['sales_eur'].sum() / 1e6:,.2f}M"
    orders = next(m for m in at.metric if m.label == "Orders").value
    assert orders == f"{df['InvoiceNo'].nunique():,}"


def test_empty_filters_show_a_message_not_an_error():
    df = pd.read_parquet(APP.parent / "data" / "sales_clean.parquet")
    dec = set(df.loc[df["date"] < "2011-01-01", "Country"])
    quiet = sorted(set(df["Country"]) - dec - {"United Kingdom"})[0]  # a country with no December 2010 sales
    at = run("views/performance.py", _filters_ready=True, _range=("Dec 2010", "Dec 2010"), region="International", countries=[quiet],
             segments=[], currency="€ Euro", quick=None)
    assert not at.exception
    assert any("No sales match" in w.value for w in at.warning)
