import streamlit as st

from lib import filters, ui
from lib.data import raw_file_bytes

c = filters.ctx()
ui.page_header("About the data & glossary", "Where the numbers come from, what every term means, and the technical detail behind the dashboard.")

about, glossary, dictionary, technical = st.tabs(["About the data", "Glossary", "Data dictionary", "For technical reviewers"])

with about:
    st.markdown(
        f"""
#### In short
This dashboard covers **{len(c.full):,} product sales lines** from a UK-based online shop selling giftware, mostly to other
businesses, between **December 2010 and November 2011**. Prices are in pounds; euro values use the European Central Bank's
exchange rate for each day.

#### What is included
- Product sales to customers the shop could identify (each has a customer number).
- Twelve complete months. The original data runs to 9 December 2011, so that partial month is left out.

#### What was removed, and why
| Removed | Why |
|---|---|
| Duplicate lines | The same line entered twice |
| Lines without a customer number | Can't be tied to a customer (about a sixth of sales value) |
| Orders cancelled in full | A sale and its matching cancellation: it never really happened |
| Other cancellations and adjustments | Returns and accounting corrections, not sales |
| Postage, fees and manual adjustments | Not products |
| December 2011 | Only nine days of data |

Because unidentified customers are excluded, totals here **understate the whole business**.

#### Sources
- Sales: *Online Retail* dataset, UCI Machine Learning Repository (Chen, 2015), licensed CC BY 4.0.
- Exchange rates: European Central Bank euro reference rates.
"""
    )
    st.download_button("⬇️ Download the full cleaned dataset (Parquet, 4 MB)", raw_file_bytes(), file_name="sales_clean.parquet",
                       mime="application/octet-stream",
                       help="Opens in Python (pandas), R, DuckDB or Power BI. Every row is one product line on an invoice.")

with glossary:
    terms = {
        "Revenue": "Quantity × unit price for every product sold. Excludes postage, fees and cancelled orders.",
        "Order": "One invoice. An order can contain many products.",
        "Average order value (AOV)": "Revenue ÷ number of orders: how much a typical order is worth.",
        "Active customer": "A customer with at least one order in the period you selected.",
        "New customer": "A customer whose first order in this data falls in that month.",
        "Returning customer": "A customer who had already ordered in an earlier month.",
        "Cohort": "A group of customers who placed their first order in the same month.",
        "Retention": "The share of a cohort that orders again in a later month.",
        "Customer segment (RFM)": "A grouping by Recency (how recently), Frequency (how often) and Monetary value (how much) a customer buys.",
        "Champions": "Customers who bought recently and often.",
        "At risk": "Customers who used to buy often but have stopped recently.",
        "Exchange rate (pounds per €1)": "How many pounds one euro was worth that day. A lower number means a stronger pound.",
        "Fixed (constant) exchange rate": "Converting every month at the same rate, so changes reflect sales, not currency moves.",
        "Currency effect": "The part of a change in euro revenue caused by the exchange rate rather than by selling more or less.",
        "Largest account's share": "How much of a country's revenue comes from its single biggest customer.",
        "80/20 (Pareto)": "The common pattern where a small share of products or customers brings most of the revenue.",
    }
    for term, meaning in terms.items():
        st.markdown(f"**{term}** — {meaning}")

with dictionary:
    st.markdown("One row per product line on an invoice.")
    st.dataframe(
        [
            {"Column": "InvoiceNo", "Type": "text", "Meaning": "Invoice (order) number"},
            {"Column": "InvoiceDate", "Type": "date & time", "Meaning": "When the order was placed"},
            {"Column": "date", "Type": "date", "Meaning": "Order date without the time"},
            {"Column": "StockCode", "Type": "text", "Meaning": "Product code"},
            {"Column": "Description", "Type": "text", "Meaning": "Product name as written on the invoice"},
            {"Column": "Quantity", "Type": "whole number", "Meaning": "Units on this line"},
            {"Column": "UnitPrice", "Type": "number", "Meaning": "Price per unit in pounds"},
            {"Column": "CustomerID", "Type": "text", "Meaning": "Customer number (no personal details in the data)"},
            {"Column": "Country", "Type": "text", "Meaning": "Customer's country"},
            {"Column": "sales_gbp", "Type": "number", "Meaning": "Quantity × UnitPrice, in pounds"},
            {"Column": "gbp_per_eur", "Type": "number", "Meaning": "ECB exchange rate that day (pounds per €1)"},
            {"Column": "sales_eur", "Type": "number", "Meaning": "sales_gbp ÷ gbp_per_eur, in euros"},
        ],
        hide_index=True, width="stretch",
    )
    st.caption("The dashboard also derives: month, region (UK / International), weekday, hour, a single product name per code, "
               "each customer's first-order month and RFM segment.")

with technical:
    st.markdown(
        """
#### Architecture
- **Input:** one file, `data/sales_clean.parquet` (371,414 rows × 12 columns). The dashboard does no cleaning itself.
- **App:** Streamlit multipage app (`streamlit_app.py` + `pages/`), charts in Plotly.
- **Logic:** `lib/metrics.py` (all business metrics), `lib/filters.py` (sidebar and shareable URLs), `lib/data.py` (loading and derived columns).
- **Performance:** the file is read once and cached; filtering is in-memory pandas, so changes apply instantly.

#### Methodology notes
- **Euro conversion:** ECB reference rate for the invoice date, last published rate carried forward over weekends and holidays.
- **Segments and first-order month** are computed once on the full dataset, so filters never reclassify a customer.
- **Period comparison:** KPI changes compare the selected months with the same number of months immediately before, under the same filters.
- **Known limitations:** one year only (seasonality and growth can't be separated); customers active before December 2010 look "new" in the first months; reference rates are a proxy for the rates the company actually received.

#### Data quality checks behind the input file
No duplicate lines · every line has a customer, a positive quantity and price · no cancellation or adjustment invoices ·
no postage or fee codes · every line has an exchange rate · dates within Dec 2010 – Nov 2011.
"""
    )
