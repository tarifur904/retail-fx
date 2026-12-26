import plotly.express as px
import streamlit as st

from lib import charts, filters, metrics, ui

c = filters.ctx()
ui.page_header("Explore", "Build your own view: choose what to measure, how to break it down, and how to show it. "
               "Then download the numbers for your own analysis.")
ui.need_rows(c.df)

st.markdown("Some to try: Revenue by Weekday split by Region, Customers by Month split by Customer segment, "
            "or Average order value by Country as a table.")

MEASURES = {
    "Revenue": lambda g: g[c.col].sum(),
    "Orders": lambda g: g["InvoiceNo"].nunique(),
    "Customers": lambda g: g["CustomerID"].nunique(),
    "Units sold": lambda g: g["Quantity"].sum(),
    "Average order value": lambda g: g[c.col].sum() / g["InvoiceNo"].nunique(),
    "Revenue per customer": lambda g: g[c.col].sum() / g["CustomerID"].nunique(),
}
MONEY = {"Revenue", "Average order value", "Revenue per customer"}
BREAKDOWNS = {"Month": "month", "Country": "Country", "Region": "region", "Customer segment": "segment",
              "Weekday": "weekday", "Hour of day": "hour", "Product": "product"}
SPLITS = {"Nothing": None, "Region": "region", "Customer segment": "segment"}

a, b, d, e = st.columns(4)
measure = a.selectbox("Measure", list(MEASURES), help="The number you want to see.")
by_label = b.selectbox("Break down by", list(BREAKDOWNS), help="How to group the data.")
split_label = d.selectbox("Split by", list(SPLITS), help="Optional: compare groups side by side in different colours.")
chart_type = e.selectbox("Show as", ["Bar chart", "Line chart", "Table"])
by, split = BREAKDOWNS[by_label], SPLITS[split_label]
if split == by:
    split = None

keys = [by] + ([split] if split else [])
result = c.df.groupby(keys).apply(MEASURES[measure], include_groups=False).rename(measure).reset_index()

high_cardinality = by in ("Country", "product")
if high_cardinality:
    limit = st.slider("Show the top", 5, 50, 15, help="Only the biggest groups, to keep the chart readable.")
    totals = result.groupby(by)[measure].sum().nlargest(limit).index
    result = result[result[by].isin(totals)]
if by == "weekday":
    result["_o"] = result[by].map({d: i for i, d in enumerate(metrics.WEEKDAYS)})
    result = result.sort_values("_o").drop(columns="_o")
elif high_cardinality:
    result = result.sort_values(measure, ascending=False)
else:
    result = result.sort_values(keys)

is_money = measure in MONEY
if chart_type == "Table" or result.empty:
    pass
else:
    kwargs = dict(x=by, y=measure, color=split,
                  color_discrete_map=charts.SEGMENT_COLORS | {"UK": charts.NAVY, "International": charts.GOLD},
                  color_discrete_sequence=[charts.NAVY, charts.GOLD, charts.TEAL, charts.GREY, charts.RED])
    if high_cardinality and chart_type == "Bar chart":
        kwargs.update(x=measure, y=by, orientation="h")
    fig = px.bar(**kwargs, data_frame=result, barmode="group") if chart_type == "Bar chart" else px.line(data_frame=result, markers=True, **kwargs)
    axis = fig.update_xaxes if kwargs.get("orientation") == "h" else fig.update_yaxes
    axis(tickprefix=c.sym if is_money else "", tickformat="~s")
    if high_cardinality and chart_type == "Bar chart":
        fig.update_yaxes(autorange="reversed", title=None)
    if by == "month":
        fig.update_xaxes(dtick="M1", tickformat="%b<br>%y")
    fig.update_layout(title=f"{measure} by {by_label.lower()}" + (f", split by {split_label.lower()}" if split else ""),
                      legend_title_text=None)
    labels = {by: by_label, measure: measure}
    fig.for_each_xaxis(lambda ax: ax.update(title=labels.get(ax.title.text, ax.title.text)))
    fig.for_each_yaxis(lambda ax: ax.update(title=labels.get(ax.title.text, ax.title.text)))
    st.plotly_chart(charts.style(fig, 420), config=charts.CONFIG, width="stretch")

show = result.copy()
if by == "month":
    show[by] = show[by].dt.strftime("%b %Y")
st.dataframe(show.rename(columns={by: by_label, **({split: split_label} if split else {})}), hide_index=True, width="stretch",
             column_config={measure: st.column_config.NumberColumn(format=(f"{c.sym}%,.0f" if is_money else "%,.0f"))})

d1, d2 = st.columns(2)
d1.download_button("Download this table (CSV)", show.to_csv(index=False).encode(), file_name="retail_explore.csv",
                   mime="text/csv", width="stretch", help="The exact numbers above, for Excel or Google Sheets.", icon=":material/download:")
LIMIT = 150_000
if len(c.df) <= LIMIT:
    cols_out = ["InvoiceNo", "InvoiceDate", "StockCode", "product", "Quantity", "UnitPrice", "CustomerID", "Country",
                "segment", "sales_gbp", "gbp_per_eur", "sales_eur"]
    d2.download_button(f"Download the {len(c.df):,} filtered sales lines (CSV)", c.df[cols_out].to_csv(index=False).encode(),
                       file_name="retail_sales_filtered.csv", mime="text/csv", width="stretch",
                       help="Every invoice line matching the sidebar filters.", icon=":material/download:")
else:
    d2.info(f"To download individual sales lines, narrow the filters to {LIMIT:,} lines or fewer "
            f"(currently {len(c.df):,}). The full dataset is on the *About the data* page.")

ui.tech(
    """
- The table is `groupby([breakdown, split]).apply(measure)` on the sidebar-filtered lines.
- Measures: revenue `Σ sales`, orders `nunique(InvoiceNo)`, customers `nunique(CustomerID)`, units `Σ Quantity`,
  average order value `Σ sales / nunique(InvoiceNo)`, revenue per customer `Σ sales / nunique(CustomerID)`.
- Ratios are calculated per group, never by averaging other averages.
"""
)
