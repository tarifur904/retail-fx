import plotly.graph_objects as go
import streamlit as st

from lib import charts, filters, metrics, ui

c = filters.ctx()
ui.page_header("Products", "Which products sell, how concentrated sales are, and where each product goes.")
ui.need_rows(c.df)

prod = (c.df.groupby(["StockCode", "product"])
        .agg(revenue=(c.col, "sum"), units=("Quantity", "sum"), orders=("InvoiceNo", "nunique"), customers=("CustomerID", "nunique"))
        .reset_index().sort_values("revenue", ascending=False))

left, right = st.columns([2, 1])
query = left.text_input("Search products", placeholder="e.g. cake stand, bunting, lantern",
                        help="Type part of a product name. Matching is not case-sensitive.")
top_n = right.segmented_control("How many to show", [10, 25, 50], default=10, key="pr_topn") or 10
shown = prod[prod["product"].str.contains(query, case=False, regex=False)] if query else prod
if shown.empty:
    st.warning(f"No products match “{query}”. Try a shorter word.")
    st.stop()

head = shown.head(top_n).iloc[::-1]
fig = go.Figure(go.Bar(x=head["revenue"], y=head["product"], orientation="h", marker_color=charts.NAVY,
                       customdata=head[["units", "customers"]],
                       hovertemplate="%{y}<br>" + c.sym + "%{x:,.0f} · %{customdata[0]:,} units · %{customdata[1]:,} customers<extra></extra>"))
fig.update_xaxes(tickprefix=c.sym, tickformat="~s")
fig.update_layout(title=("Matching products" if query else f"Top {top_n} products") + " by revenue")
st.plotly_chart(charts.style(fig, 140 + 24 * len(head), legend=False), config=charts.CONFIG, width="stretch")
ui.explain("Hover a bar for units sold and number of customers.")

st.subheader("How concentrated are sales?")
p = metrics.pareto(c.df, c.col)
share80 = metrics.share_for(p, 0.8)
fig = go.Figure(go.Scatter(x=p["item_share"], y=p["cum_share"], mode="lines", line=dict(color=charts.NAVY, width=3),
                           hovertemplate="Top %{x:.0%} of products<br>= %{y:.0%} of revenue<extra></extra>"))
fig.add_shape(type="line", x0=0, x1=share80, y0=0.8, y1=0.8, line=dict(color=charts.GOLD, dash="dash"))
fig.add_shape(type="line", x0=share80, x1=share80, y0=0, y1=0.8, line=dict(color=charts.GOLD, dash="dash"))
fig.add_annotation(x=share80, y=0.8, text=f"{share80:.0%} of products make 80% of revenue", showarrow=True, ax=90, ay=40)
fig.update_xaxes(tickformat=".0%", title="Share of products (best sellers first)")
fig.update_yaxes(tickformat=".0%", title="Share of revenue")
st.plotly_chart(charts.style(fig, 360, legend=False), config=charts.CONFIG, width="stretch")
ui.explain("Follow the line from left to right: it shows how much revenue the best-selling products bring in together.")
ui.takeaways([
    f"**{share80:.0%}** of the {len(p):,} products sold bring in 80% of revenue.",
    "The long tail of slow sellers is worth reviewing: each one ties up stock and catalogue space.",
])

st.subheader("Look closer at one product")
options = shown["StockCode"].head(200).tolist()
names = dict(zip(prod["StockCode"], prod["product"]))
code = st.selectbox("Product", options, format_func=lambda s: f"{names[s]}  ({s})", key="pr_product")
pd_ = c.df.loc[c.df["StockCode"].eq(code)]
row = prod.set_index("StockCode").loc[code]
cols = st.columns(4)
cols[0].metric("Revenue", ui.money(row["revenue"], c.sym))
cols[1].metric("Units sold", ui.number(row["units"]))
cols[2].metric("Customers", ui.number(row["customers"]))
cols[3].metric("Average price", ui.money(row["revenue"] / row["units"], c.sym, 2), help="Revenue divided by units sold.")
l, r = st.columns([3, 2])
with l:
    mm = metrics.monthly(pd_, c.col)
    fig = go.Figure(go.Bar(x=mm.index, y=mm["revenue"], marker_color=charts.TEAL,
                           hovertemplate="%{x|%B %Y}<br>" + c.sym + "%{y:,.0f}<extra></extra>"))
    fig.update_xaxes(dtick="M1", tickformat="%b<br>%y")
    fig.update_yaxes(tickprefix=c.sym, tickformat="~s")
    fig.update_layout(title="Revenue by month")
    st.plotly_chart(charts.style(fig, 300, legend=False), config=charts.CONFIG, width="stretch")
with r:
    bc = pd_.groupby("Country")[c.col].sum().nlargest(8).rename("Revenue").reset_index()
    st.dataframe(bc, hide_index=True, width="stretch", height=300,
                 column_config={"Revenue": st.column_config.NumberColumn(format=f"{c.sym}%,.0f")})

ui.tech(
    """
- Products are grouped by `StockCode`; the name shown is the most common description for that code (650 codes have more than one spelling in the raw data).
- **Concentration curve**: products sorted by revenue, cumulative revenue share against cumulative product share.
- Postage, fees, manual adjustments and gift vouchers were removed during cleaning, so every row here is a real product.
"""
)
