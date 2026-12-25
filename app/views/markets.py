import plotly.graph_objects as go
import streamlit as st

from lib import charts, filters, metrics, ui
from lib.data import ISO3

c = filters.ctx()
ui.page_header("Markets", "Where the customers are, how much each country is worth, and how much each depends on a few big accounts.")
ui.need_rows(c.df)

table = metrics.by_country(c.df, c.col)
measures = {
    "Revenue": ("revenue", True),
    "Customers": ("customers", False),
    "Revenue per customer": ("revenue_per_customer", True),
    "Average order value": ("aov", True),
}
pick = st.segmented_control("Colour the map by", list(measures), default="Revenue", key="mk_measure") or "Revenue"
field, is_money = measures[pick]

hide_uk = st.toggle("Leave the UK off the map", value=True,
                    help="The UK is about four fifths of revenue, so it washes out every other country. Turn this off to include it.")
mp = table.drop(index="United Kingdom", errors="ignore") if hide_uk else table
mp = mp[mp.index.isin(ISO3)]
fig = go.Figure(go.Choropleth(
    locations=[ISO3[n] for n in mp.index], z=mp[field], text=mp.index, colorscale=charts.BLUES,
    marker_line_color="white", marker_line_width=0.5,
    colorbar=dict(tickprefix=c.sym if is_money else "", tickformat="~s", title=None),
    hovertemplate="%{text}<br>" + pick + ": " + (c.sym if is_money else "") + "%{z:,.0f}<extra></extra>",
))
fig.update_geos(showframe=False, showcoastlines=False, projection_type="natural earth",
                lataxis_range=[-45, 75], showcountries=True, countrycolor="#d5dde7", landcolor="#f4f6f9")
st.plotly_chart(charts.style(fig, 420, legend=False), config=charts.CONFIG, width="stretch")
ui.explain("Darker countries have higher values. Hover a country for its number. Countries recorded as 'Unknown' are in the table but not on the map.")

uk_share = table.loc["United Kingdom", "share_of_total"] if "United Kingdom" in table.index else 0
abroad = table.drop(index="United Kingdom", errors="ignore")
concentrated = abroad[(abroad["largest_account_share"] >= 0.5) & (abroad["share_of_total"] >= 0.01)]
lines = []
if "United Kingdom" in table.index and len(table) > 1:
    lines.append(f"The UK is **{uk_share:.0%}** of revenue in this view.")
if not abroad.empty:
    lines.append(f"The largest market abroad is **{abroad.index[0]}** ({ui.money(abroad['revenue'].iloc[0], c.sym)}, {int(abroad['customers'].iloc[0])} customers).")
if not concentrated.empty:
    names = ", ".join(f"{n} ({r:.0%})" for n, r in concentrated["largest_account_share"].head(4).items())
    lines.append(f"⚠️ In some markets a single customer is at least half of all revenue (largest account's share): **{names}**. "
                 "Losing that one account would remove most of the market.")
ui.takeaways(lines)

st.subheader("All countries")
show = table.reset_index().rename(columns={
    "Country": "Country", "revenue": "Revenue", "customers": "Customers", "orders": "Orders",
    "revenue_per_customer": "Revenue per customer", "aov": "Avg order value",
    "largest_account_share": "Largest account's share", "share_of_total": "Share of revenue"})
fmt = f"{c.sym}%,.0f"
st.dataframe(
    show[["Country", "Revenue", "Share of revenue", "Customers", "Orders", "Revenue per customer", "Avg order value", "Largest account's share"]],
    hide_index=True, width="stretch", height=360,
    column_config={
        "Revenue": st.column_config.NumberColumn(format=fmt),
        "Customers": st.column_config.NumberColumn(format="localized"),
        "Orders": st.column_config.NumberColumn(format="localized"),
        "Share of revenue": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
        "Revenue per customer": st.column_config.NumberColumn(format=fmt),
        "Avg order value": st.column_config.NumberColumn(format=fmt),
        "Largest account's share": st.column_config.ProgressColumn(
            format="percent", min_value=0, max_value=1,
            help="How much of the country's revenue comes from its single biggest customer. High values mean the market is really one relationship."),
    },
)
ui.explain("Click a column header to sort. 'Largest account's share' close to 100% means one customer is the whole market.")

st.subheader("Look closer at one country")
default = abroad.index[0] if not abroad.empty else table.index[0]
country = st.selectbox("Country", list(table.index), index=list(table.index).index(default), key="mk_country")
cd = c.df.loc[c.df["Country"].eq(country)]
row = table.loc[country]
cols = st.columns(4)
cols[0].metric("Revenue", ui.money(row["revenue"], c.sym))
cols[1].metric("Customers", ui.number(row["customers"]))
cols[2].metric("Orders", ui.number(row["orders"]))
cols[3].metric("Largest account's share", ui.pct(row["largest_account_share"]),
               help="Share of this country's revenue from its biggest customer.")
left, right = st.columns([3, 2])
with left:
    mm = metrics.monthly(cd, c.col)
    fig = go.Figure(go.Bar(x=mm.index, y=mm["revenue"], marker_color=charts.NAVY,
                           hovertemplate="%{x|%B %Y}<br>" + c.sym + "%{y:,.0f}<extra></extra>"))
    fig.update_xaxes(dtick="M1", tickformat="%b<br>%y")
    fig.update_yaxes(tickprefix=c.sym, tickformat="~s")
    fig.update_layout(title=f"{country}: revenue by month")
    st.plotly_chart(charts.style(fig, 300, legend=False), config=charts.CONFIG, width="stretch")
with right:
    tp = cd.groupby("product")[c.col].sum().nlargest(8).rename("Revenue").reset_index().rename(columns={"product": "Top products"})
    st.dataframe(tp, hide_index=True, width="stretch", height=300,
                 column_config={"Revenue": st.column_config.NumberColumn(format=fmt)})

ui.tech(
    """
- Grouped by `Country` (cleaned labels: EIRE → Ireland, RSA → South Africa; placeholder values → Unknown).
- **Largest account's share** = max over customers of `sum(revenue)` within the country ÷ country revenue.
- Map: Plotly choropleth on ISO-3 codes; Channel Islands is drawn as Jersey.
"""
)
