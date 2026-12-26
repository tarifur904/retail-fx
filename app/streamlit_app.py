"""Retail sales dashboard: entry point.

Run locally:  uv run streamlit run app/streamlit_app.py
The app reads one file, data/sales_clean.parquet (the cleaned sales lines).
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `lib` imports work however the app is started
from lib import filters, ui  # noqa: E402
from lib.data import load_sales

st.set_page_config(page_title="Retail Sales Dashboard", page_icon=":material/bar_chart:", layout="wide",
                   initial_sidebar_state="auto")
ui.inject_css()

full = load_sales()
st.session_state["_ctx"] = filters.sidebar(full)

nav = st.navigation(
    {
        "Start here": [
            st.Page("views/summary.py", title="Summary & actions", icon=":material/task_alt:", default=True),
        ],
        "Dashboard": [
            st.Page("views/performance.py", title="Performance", icon=":material/dashboard:"),
            st.Page("views/currency.py", title="Revenue & currency", icon=":material/currency_exchange:"),
            st.Page("views/markets.py", title="Markets", icon=":material/public:"),
            st.Page("views/customers.py", title="Customers", icon=":material/group:"),
            st.Page("views/products.py", title="Products", icon=":material/inventory_2:"),
        ],
        "Do your own analysis": [
            st.Page("views/explore.py", title="Explore", icon=":material/query_stats:"),
            st.Page("views/about.py", title="About the data & glossary", icon=":material/menu_book:"),
        ],
    }
)
nav.run()
