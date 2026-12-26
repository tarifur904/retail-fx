import numpy as np
import plotly.graph_objects as go
import streamlit as st

from lib import charts, filters, metrics, ui

c = filters.ctx()
ui.page_header("Customers", "Who buys, whether they come back, and which groups of customers matter most.")
ui.need_rows(c.df)

per_cust = c.df.groupby("CustomerID").agg(orders=("InvoiceNo", "nunique"), revenue=(c.col, "sum"))
n = len(per_cust)
ui.small_sample(n)
cols = st.columns(4)
cols[0].metric("Active customers", ui.number(n), help="Customers with at least one order in the selected view.")
cols[1].metric("Bought more than once", ui.pct((per_cust["orders"] > 1).mean()),
               help="Share of these customers who placed two or more orders in the selected period.")
cols[2].metric("Orders per customer", f"{per_cust['orders'].mean():.1f}", help="Average number of orders per customer.")
cols[3].metric("Revenue per customer", ui.money(per_cust["revenue"].mean(), c.sym), help="Average revenue per customer.")

# --- new vs returning ---------------------------------------------------------
st.subheader("New and returning customers")
nvr = metrics.new_vs_returning(c.df)
fig = go.Figure()
fig.add_bar(x=nvr.index, y=nvr["Returning"], name="Returning", marker_color=charts.NAVY,
            hovertemplate="%{x|%b %Y}<br>Returning: %{y:,}<extra></extra>")
fig.add_bar(x=nvr.index, y=nvr["New"], name="New (first order in this data)", marker_color=charts.GOLD,
            hovertemplate="%{x|%b %Y}<br>New: %{y:,}<extra></extra>")
fig.update_layout(barmode="stack")
fig.update_xaxes(dtick="M1", tickformat="%b<br>%y")
st.plotly_chart(charts.style(fig, 320), config=charts.CONFIG, width="stretch")
ui.explain("Each bar counts customers who ordered that month. Gold ones were buying for the first time. "
           "December 2010 is all 'new' only because the data starts then.")

# --- cohorts --------------------------------------------------------------------
st.subheader("Do new customers come back?")
ret, sizes = metrics.cohort_retention(c.df)
min_size = st.slider("Hide groups smaller than", 1, 100, 20, help="Small groups give jumpy percentages. Raise this to hide them.")
keep = sizes[sizes >= min_size].index
ret = ret.loc[ret.index.isin(keep)]
if 0 in ret.columns:
    ret = ret.drop(columns=0)
if ret.empty or ret.dropna(how="all").empty:
    st.info("Not enough customers in this view to show retention. Try widening the filters or lowering the size limit.")
else:
    ret = ret.dropna(how="all")
    z = ret.values
    fig = go.Figure(go.Heatmap(
        z=z, x=[f"{a} mo" for a in ret.columns], y=[f"{d:%b %Y} ({int(sizes[d])})" for d in ret.index],
        colorscale=charts.BLUES, zmin=0, zmax=0.5, texttemplate="%{z:.0%}", hovertemplate="First order %{y}<br>%{x} later: %{z:.0%} bought again<extra></extra>",
        colorbar=dict(tickformat=".0%"),
    ))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="Months after first order", side="top")
    st.plotly_chart(charts.style(fig, 80 + 34 * len(ret), legend=False), config=charts.CONFIG, width="stretch")
    ui.explain("Each row is a group of customers who first ordered in the same month (group size in brackets). "
               "Read across: the share who ordered again 1, 2, 3… months later.")
    first_month = ret.iloc[:, 0].iloc[1:] if len(ret) > 1 else ret.iloc[:, 0]
    if first_month.notna().any():
        ui.takeaways([
            f"Usually only {first_month.min():.0%} to {first_month.max():.0%} of new customers order again the next month.",
            "The top row (December 2010) looks more loyal than the rest because many of those customers were already buying before this data starts.",
            "Getting a second order soon after the first matters most, because each extra point carries through every later month.",
        ])

# --- segments -------------------------------------------------------------------
st.subheader("Customer segments")
st.markdown("Customers are grouped by **how recently** and **how often** they buy, scored against everyone else over the full year.")
seg = c.df.groupby("segment").agg(customers=("CustomerID", "nunique"), revenue=(c.col, "sum")).reindex(metrics.SEGMENT_ORDER).dropna()
seg["share_customers"] = seg["customers"] / seg["customers"].sum()
seg["share_revenue"] = seg["revenue"] / seg["revenue"].sum()
fig = go.Figure()
fig.add_bar(y=seg.index, x=seg["share_customers"], name="Share of customers", orientation="h", marker_color=charts.GREY,
            hovertemplate="%{y}: %{x:.0%} of customers<extra></extra>")
fig.add_bar(y=seg.index, x=seg["share_revenue"], name="Share of revenue", orientation="h", marker_color=charts.NAVY,
            hovertemplate="%{y}: %{x:.0%} of revenue<extra></extra>")
fig.update_layout(barmode="group")
fig.update_yaxes(autorange="reversed")
fig.update_xaxes(tickformat=".0%")
st.plotly_chart(charts.style(fig, 340), config=charts.CONFIG, width="stretch")
ui.explain("Grey: how many customers are in the group. Navy: how much revenue they bring. A navy bar longer than grey means a valuable group.")

guide = [{"Segment": name, "Who they are": who, "What to do": action,
          "Customers": int(seg.loc[name, "customers"]) if name in seg.index else 0,
          "Share of revenue": float(seg.loc[name, "share_revenue"]) if name in seg.index else 0.0}
         for name, who, action in metrics.SEGMENT_RULES]
st.dataframe(guide, hide_index=True, width="stretch",
             column_config={"Share of revenue": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                            "Who they are": st.column_config.TextColumn(width="large"),
                            "What to do": st.column_config.TextColumn(width="large")})

if "Champions" in seg.index and "At risk" in seg.index:
    ui.takeaways([
        f"**Champions** are {seg.loc['Champions', 'share_customers']:.0%} of customers but bring **{seg.loc['Champions', 'share_revenue']:.0%}** of revenue.",
        f"**At risk** customers ({int(seg.loc['At risk', 'customers']):,}) used to buy often and still represent "
        f"{seg.loc['At risk', 'share_revenue']:.0%} of revenue. They already know the shop, so they cost less to win back than new customers.",
    ])

st.markdown("##### Customers in a segment")
pick = st.selectbox("Segment", list(seg.index), key="cu_segment")
ids =c.df.loc[c.df["segment"].eq(pick), "CustomerID"].unique()
view = (c.df.loc[c.df["CustomerID"].isin(ids)].groupby("CustomerID")
        .agg(Country=("Country", lambda s: s.mode().iat[0]), Orders=("InvoiceNo", "nunique"), Revenue=(c.col, "sum"),
             **{"Last order": ("date", "max")})
        .sort_values("Revenue", ascending=False).head(50).reset_index()
        .rename(columns={"CustomerID": "Customer"}))
st.dataframe(view, hide_index=True, width="stretch", height=300,
             column_config={"Revenue": st.column_config.NumberColumn(format=f"{c.sym}%,.0f"),
                            "Last order": st.column_config.DateColumn(format="D MMM YYYY")})
ui.explain("Top 50 customers in the segment by revenue in the current view. Customer numbers are the shop's IDs; no personal details are in the data.")

ui.tech(
    """
- **First order month** = each customer's earliest invoice in the full dataset (the data starts 1 Dec 2010, so earlier history is unknown).
- **Retention** = customers with an order in month *first + N* ÷ customers whose first order was in that month.
- **Segments (RFM)**: recency (days since last order before 1 Dec 2011), frequency (distinct invoices) and monetary value, each scored 1 to 5 by quintile on the full year (ranked first to break ties).
  Champions R≥4 & F≥4 · Loyal R≥3 & F≥3 · New or promising R≥4 & F≤2 · At risk R≤2 & F≥3 · Hibernating R≤2 & F≤2 · otherwise Needs attention.
- Segments are fixed per customer, so filters change who is *shown*, never which segment someone is in.
"""
)
