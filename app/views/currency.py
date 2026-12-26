import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from lib import charts, filters, metrics, ui
from lib.data import year_average_rate

c = filters.ctx()
ui.page_header(
    "Revenue & currency",
    "The shop sells in pounds but this view reports in euros. When the pound gets stronger or weaker, euro revenue changes "
    "even if the shop sells exactly the same. This page separates the two.",
)
ui.need_rows(c.df)
if c.sym == "£":
    st.info("This page is about converting pounds to euros, so it always shows euros, whatever the currency filter says.")

with st.expander("How the comparison works"):
    st.markdown(
        """
Imagine converting every month's pounds to euros at **the same exchange rate**. Then the only thing that can change
revenue is **selling more or less**. The difference between that and the real euro revenue is the **currency effect**:
the part of the change caused by the exchange rate, not by the business.

The slider below sets that fixed rate. It starts at the year's average, but you can try any rate to see what
revenue would have looked like.
"""
    )

avg = year_average_rate()
rate = st.slider("Fixed exchange rate (pounds per €1)", 0.80, 0.94, round(avg, 4), 0.0005, format="£%.4f",
                 help=f"How many pounds one euro is worth in the comparison. The year's average was £{avg:.3f}. "
                      "A higher number means a weaker pound.")
m = metrics.monthly(c.df, "sales_eur")
cc = metrics.constant_currency(m, rate)

total_effect = cc["currency_effect"].sum()
biggest = cc["effect_share"].abs().max()
cols = st.columns(4)
cols[0].metric("Actual revenue (€)", ui.money(cc["revenue_eur"].sum(), "€"),
               help="Revenue converted at each day's real exchange rate.")
cols[1].metric("At the fixed rate (€)", ui.money(cc["at_fixed_rate"].sum(), "€"),
               help="Revenue if every pound had been converted at the slider's rate.")
cols[2].metric("Currency effect", ui.money(total_effect, "€"),
               help="Actual minus fixed-rate revenue. Positive means the exchange rate added euros.")
cols[3].metric("Largest monthly effect", ui.pct(biggest, 1),
               help="The biggest share of a single month's revenue explained by the exchange rate.")

fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.68, 0.32], vertical_spacing=0.08,
                    subplot_titles=("Monthly revenue: actual vs fixed rate", "Currency effect"))
fig.add_bar(x=cc.index, y=cc["revenue_eur"], name="Actual revenue", marker_color=charts.NAVY,
            hovertemplate="%{x|%B %Y}<br>Actual: €%{y:,.0f}<extra></extra>", row=1, col=1)
fig.add_scatter(x=cc.index, y=cc["at_fixed_rate"], name=f"At £{rate:.3f} per €", mode="lines+markers",
                line=dict(color=charts.GOLD, width=3), hovertemplate="%{x|%B %Y}<br>At fixed rate: €%{y:,.0f}<extra></extra>",
                row=1, col=1)
fig.add_bar(x=cc.index, y=cc["currency_effect"], name="Currency effect", showlegend=False,
            marker_color=[charts.TEAL if v >= 0 else charts.RED for v in cc["currency_effect"]],
            customdata=cc["effect_share"], hovertemplate="%{x|%B %Y}<br>Effect: €%{y:,.0f} (%{customdata:.1%})<extra></extra>",
            row=2, col=1)
fig.update_xaxes(dtick="M1", tickformat="%b<br>%Y", row=2, col=1)
fig.update_yaxes(tickprefix="€", tickformat="~s")
st.plotly_chart(charts.style(fig, 560), config=charts.CONFIG, width="stretch")
ui.explain("Bars are real euro revenue; the gold line is the same pounds at one fixed rate. "
           "Teal bars below mean the exchange rate helped that month, red means it hurt.")

growth_actual = cc["revenue_eur"].iloc[-1] / cc["revenue_eur"].iloc[0] - 1 if len(cc) > 1 else None
growth_fixed = cc["at_fixed_rate"].iloc[-1] / cc["at_fixed_rate"].iloc[0] - 1 if len(cc) > 1 else None
ui.takeaways([
    f"At most **{biggest:.1%}** of any month's euro revenue came from the exchange rate. "
    + ("The rest is the business selling more or less." if biggest < 0.05 else "That is a big enough share that currency moves mattered here."),
    f"From the first to the last month, revenue changed **{growth_actual:+.0%}** in real euros and **{growth_fixed:+.0%}** at a fixed rate, "
    + ("so the growth comes from sales." if abs(growth_actual - growth_fixed) < 0.1 else "so part of the growth comes from the exchange rate.")
    if growth_actual is not None else "",
])

st.subheader("The exchange rate during the year")
rates = c.full.drop_duplicates("date").set_index("date")["gbp_per_eur"].sort_index()
rates = rates[(rates.index >= c.months[0]) & (rates.index < c.months[-1] + pd.offsets.MonthBegin(1))]
fig = go.Figure(go.Scatter(x=rates.index, y=rates.values, mode="lines", line=dict(color=charts.NAVY),
                           hovertemplate="%{x|%d %b %Y}<br>£%{y:.4f} per €1<extra></extra>"))
fig.add_hline(y=rate, line_dash="dash", line_color=charts.GOLD, annotation_text=f"fixed rate £{rate:.3f}",
              annotation_position="top left")
fig.update_yaxes(tickprefix="£")
st.plotly_chart(charts.style(fig, 300, legend=False), config=charts.CONFIG, width="stretch")
ui.explain("Pounds per euro on each day with sales. Lower means a stronger pound, so each pound buys more euros.")

ui.tech(
    """
- `gbp_per_eur` is the European Central Bank reference rate for the invoice date; weekends and holidays use the last published rate.
- `sales_eur = sales_gbp / gbp_per_eur` per line, summed by month.
- **At fixed rate** = monthly `sales_gbp / fixed_rate`. **Currency effect** = actual € − fixed-rate €.
- With the default (the year's revenue-weighted average rate, `Σ sales_gbp / Σ sales_eur`), the effects sum to zero over the full year.
- This page ignores the currency filter: the question only makes sense in euros.
"""
)
