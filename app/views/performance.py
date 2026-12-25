import numpy as np
import plotly.graph_objects as go
import streamlit as st

from lib import charts, filters, metrics, ui

c = filters.ctx()
ui.page_header(
    "Sales performance",
    "Sales of a UK online gift retailer to its identified customers, December 2010 to November 2011. "
    "Use the filters in the sidebar (tap » on a phone) to focus on a period, region, country or customer group.",
)

with st.expander("👋 New here? How to use this dashboard", expanded=False):
    st.markdown(
        """
1. **Pick what you want to look at** in the sidebar (on a phone, tap **»** at the top left): months, region, countries or customer group. Every page updates.
2. **Read the tiles and charts.** Hover over any chart for exact values. The 💡 boxes explain what the current view means in plain words.
3. **Go deeper** with the pages on the left: *Revenue & currency*, *Markets*, *Customers*, *Products*.
   On **Explore** you can build your own chart and download the numbers.

Unfamiliar term? Hover the ⓘ next to it, or open **About the data & glossary**.
Technical detail lives in the 🔧 boxes at the bottom of each page.
"""
    )

ui.need_rows(c.df)
k = metrics.kpis(c.df, c.col)
kp = metrics.kpis(c.prev, c.col) if c.prev is not None and not c.prev.empty else None
m = metrics.monthly(c.df, c.col)


def change(key):
    if kp is None or not kp[key]:
        return None
    return f"{k[key] / kp[key] - 1:+.0%}"


cols = st.columns(4)
cols[0].metric("Revenue", ui.money(k["revenue"], c.sym), change("revenue"), delta_description=c.compare_label or None,
               help="Value of everything sold in the selected period (quantity × price), excluding postage, fees and cancelled orders.",
               chart_data=m["revenue"].round(0).tolist(), chart_type="area")
cols[1].metric("Orders", ui.number(k["orders"]), change("orders"), delta_description=c.compare_label or None,
               help="Number of separate invoices. One order can contain many products.",
               chart_data=m["orders"].tolist(), chart_type="area")
cols[2].metric("Customers", ui.number(k["customers"]), change("customers"), delta_description=c.compare_label or None,
               help="Number of different customers who bought at least once in the period.",
               chart_data=m["customers"].tolist(), chart_type="area")
cols[3].metric("Average order value", ui.money(k["aov"], c.sym), change("aov"), delta_description=c.compare_label or None,
               help="Revenue divided by orders: how much a typical order is worth.",
               chart_data=m["aov"].round(0).tolist(), chart_type="area")
if kp is None:
    st.caption("Percentage changes appear when the selected period has an earlier period of the same length to compare with "
               "(for example, choose *Last 3 months*).")

# --- plain-language takeaways -------------------------------------------------
lines = []
if len(m) >= 2:
    first, last = m.index[0], m.index[-1]
    ch = m["revenue"].iloc[-1] / m["revenue"].iloc[0] - 1
    lines.append(f"Monthly revenue went from **{ui.money(m['revenue'].iloc[0], c.sym)}** in {first:%B %Y} to "
                 f"**{ui.money(m['revenue'].iloc[-1], c.sym)}** in {last:%B %Y} ({ch:+.0%}).")
    best = m["revenue"].idxmax()
    lines.append(f"The best month was **{best:%B %Y}** with {ui.money(m['revenue'].max(), c.sym)}.")
intl = c.df.loc[c.df["region"].eq("International")]
if not intl.empty and c.df["region"].nunique() > 1:
    top = intl.groupby("Country")[c.col].sum().sort_values(ascending=False)
    lines.append(f"Customers outside the UK bring in **{intl[c.col].sum() / k['revenue']:.0%}** of revenue; the biggest market abroad is **{top.index[0]}**.")
cust = c.df.groupby("CustomerID")[c.col].sum().sort_values(ascending=False)
if len(cust) >= 20:
    top10 = cust.head(max(1, len(cust) // 10)).sum() / cust.sum()
    lines.append(f"The top 10% of customers account for **{top10:.0%}** of revenue.")
ui.takeaways(lines)

# --- trend ---------------------------------------------------------------------
st.subheader("Month by month")
choice = st.segmented_control("Show", ["Revenue", "Orders", "Customers", "Average order value"], default="Revenue",
                              key="ov_metric", label_visibility="collapsed")
choice = choice or "Revenue"
field = {"Revenue": "revenue", "Orders": "orders", "Customers": "customers", "Average order value": "aov"}[choice]
is_money = field in ("revenue", "aov")
fig = go.Figure(go.Bar(
    x=m.index, y=m[field], marker_color=charts.NAVY,
    hovertemplate="%{x|%B %Y}<br>" + choice + ": " + (c.sym + "%{y:,.0f}" if is_money else "%{y:,.0f}") + "<extra></extra>",
))
fig.update_xaxes(dtick="M1", tickformat="%b<br>%Y")
fig.update_yaxes(tickprefix=c.sym if is_money else "", tickformat="~s")
st.plotly_chart(charts.style(fig, 340, legend=False), config=charts.CONFIG, width="stretch")
ui.explain("Each bar is one calendar month. Use the buttons above to switch between revenue, orders, customers and order size.")

# --- region split and top products ---------------------------------------------
left, right = st.columns(2)
with left:
    st.subheader("UK and international")
    split = c.df.groupby(["month", "region"])[c.col].sum().unstack(fill_value=0)
    fig = go.Figure()
    for region, color in [("UK", charts.NAVY), ("International", charts.GOLD)]:
        if region in split:
            fig.add_bar(x=split.index, y=split[region], name=region, marker_color=color,
                        hovertemplate="%{x|%b %Y}<br>" + region + ": " + c.sym + "%{y:,.0f}<extra></extra>")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(dtick="M2", tickformat="%b %y")
    fig.update_yaxes(tickprefix=c.sym, tickformat="~s")
    st.plotly_chart(charts.style(fig, 320), config=charts.CONFIG, width="stretch")
    ui.explain("Navy is the UK, gold is customers abroad. Bar height is total revenue.")
with right:
    st.subheader("Top 5 products")
    tp = c.df.groupby("product")[c.col].sum().nlargest(5).sort_values()
    fig = go.Figure(go.Bar(x=tp.values, y=tp.index, orientation="h", marker_color=charts.TEAL,
                           hovertemplate="%{y}<br>" + c.sym + "%{x:,.0f}<extra></extra>"))
    fig.update_xaxes(tickprefix=c.sym, tickformat="~s")
    st.plotly_chart(charts.style(fig, 320, legend=False), config=charts.CONFIG, width="stretch")
    ui.explain("Products ranked by revenue in the current view. See the Products page for more.")

# --- timing -------------------------------------------------------------------
st.subheader("When do customers order?")
wh = metrics.weekday_hour(c.df, c.col)
fig = go.Figure(go.Heatmap(z=wh.values, x=[f"{h}:00" for h in wh.columns], y=wh.index, colorscale=charts.BLUES,
                           hovertemplate="%{y} %{x}<br>" + c.sym + "%{z:,.0f}<extra></extra>", colorbar=dict(tickprefix=c.sym, tickformat="~s")))
fig.update_yaxes(autorange="reversed")
st.plotly_chart(charts.style(fig, 300, legend=False), config=charts.CONFIG, width="stretch")
by_day = c.df.groupby("weekday")[c.col].sum()
missing = [d for d in metrics.WEEKDAYS if d not in by_day.index]
peak_hour = c.df.groupby("hour")[c.col].sum().idxmax()
ui.takeaways([
    f"Busiest day: **{by_day.idxmax()}**. Busiest hour: **{peak_hour}:00–{peak_hour + 1}:00**.",
    f"No orders at all on **{', '.join(missing)}**: customers order like businesses, during the working week." if missing else "",
], title="Ordering pattern")

ui.tech(
    """
- **Source:** `data/sales_clean.parquet`, one row per invoice line (371,414 rows), already cleaned.
- **Revenue** = `sum(Quantity × UnitPrice)` per line, in pounds (`sales_gbp`) or converted at the ECB rate for that day (`sales_eur = sales_gbp / gbp_per_eur`).
- **Orders** = distinct `InvoiceNo`. **Customers** = distinct `CustomerID`. **Average order value** = revenue / orders.
- **Change** compares the selected months with the same number of months immediately before, under the same filters.
- **Customer segments** are scored once on the full year, so filtering never changes which segment a customer belongs to.
- Charts: Plotly. App: Streamlit. Filters live in `lib/filters.py`, metrics in `lib/metrics.py`.
"""
)
