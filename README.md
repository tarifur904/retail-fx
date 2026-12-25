# Retail sales and currency analysis

**By [Tarifur Rahman](https://www.linkedin.com/in/tarifur/).** A year of online retail orders, cleaned in Python, converted from pounds to euros with daily ECB exchange rates, and turned into an interactive dashboard a business user can explore without writing code.

**[Open the live dashboard →](https://tarifur-retail-fx.streamlit.app/)**

| | |
|---|---|
| **Data** | [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) (541,909 order lines, Dec 2010 to Dec 2011) and [ECB daily euro reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) |
| **Cleaning** | Duplicates, cancelled orders, returns, fees and postage removed with a rule per step; 371,414 clean sales lines kept |
| **Notebook** | [`notebooks/retail_fx_analysis.ipynb`](notebooks/retail_fx_analysis.ipynb): every cleaning step, then revenue, currency effect, customers, retention and products |
| **Dashboard** | Streamlit app in [`app/`](app): a summary with recommended actions, five dashboard pages, and a page to explore the data yourself |

## What's where

```
notebooks/   the analysis, step by step (opens on GitHub)
src/         the cleaning rules and metrics the notebook uses
app/         the Streamlit dashboard; reads only app/data/sales_clean.parquet
tests/       tests for the cleaning rules and every dashboard page
```

## Run it

Uses [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer.

```bash
uv sync
uv run streamlit run app/streamlit_app.py   # the dashboard
uv run jupyter lab notebooks/               # the notebook (downloads the raw data on first run)
uv run pytest                               # 24 tests
```

<sub>The raw data is public and downloaded by the code; it isn't stored in this repo.</sub>
