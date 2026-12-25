import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import charts, filters, metrics, ui
from lib.data import year_average_rate

c = filters.ctx()
full, col, sym = c.full, c.col, c.sym  # the whole year, whatever the sidebar filters say

ui.page_header("Summary & actions", "What happened in twelve months, and what I would do about it.")

# ----------------------------------------------------------------------------- numbers
m = metrics.monthly(full, col)
cc = metrics.constant_currency(metrics.monthly(full, "sales_eur"), year_average_rate())
growth = m["revenue"].iloc[-1] / m["revenue"].iloc[0] - 1
fx_max = cc["effect_share"].abs().max()

countries = metrics.by_country(full, col)
abroad = countries.drop(index="United Kingdom", errors="ignore")
concentrated = abroad[(abroad["largest_account_share"] >= 0.5) & (abroad["share_of_total"] >= 0.01)]
top_accounts = full.loc[full["Country"].isin(concentrated.index)].groupby(["Country", "CustomerID"])[col].sum() \
    .groupby("Country").max()

cust_rev = full.groupby("CustomerID")[col].sum().sort_values(ascending=False)
top10_share = cust_rev.head(len(cust_rev) // 10).sum() / cust_rev.sum()

segments = full.groupby("segment").agg(customers=("CustomerID", "nunique"), revenue=(col, "sum"))
at_risk_n, at_risk_rev = int(segments.loc["At risk", "customers"]), segments.loc["At risk", "revenue"]

ret, sizes = metrics.cohort_retention(full)
m1 = ret[1].iloc[1:].dropna()            # next-month return rate, cohorts from Jan 2011 (Dec 2010 is inflated)
new_customers = int(sizes.iloc[1:].sum())
aov = full[col].sum() / full["InvoiceNo"].nunique()

p = metrics.pareto(full, col)
tail = p.loc[p["cum_share"] > 0.8]

wh = full.assign(peak=full["weekday"].isin(["Tuesday", "Wednesday", "Thursday"]) & full["hour"].between(10, 12))
peak_share = wh.loc[wh["peak"], col].sum() / wh[col].sum()

# ----------------------------------------------------------------------------- three numbers
cols = st.columns(3)
headlines = [
    (f"{growth:+.0%}", "Revenue growth, Dec → Nov", f"Real growth: currency explains at most {fx_max:.1%} of any month.",
     "views/currency.py", "Currency check"),
    (f"{top10_share:.0%}", "of revenue from the top 10% of customers",
     f"In {len(concentrated)} markets abroad, one customer is half the market or more.", "views/markets.py", "Markets"),
    (f"{m1.mean():.0%}", "of new customers order again next month", "Repeat orders are the biggest growth lever.",
     "views/customers.py", "Retention"),
]
for box, (value, label, note, page, link) in zip(cols, headlines):
    with box.container(border=True):
        st.markdown(f"<div style='font-size:2.4rem;font-weight:700;color:#14243a;line-height:1.1'>{value}</div>"
                    f"<div style='font-weight:600;color:#25354b;margin:0.15rem 0 0.35rem'>{label}</div>",
                    unsafe_allow_html=True)
        st.caption(note)
        st.page_link(page, label=link, icon=":material/arrow_forward:")

st.markdown("🧹 **Caught before analysis:** a 74,215-jar order cancelled 16 minutes later, plus duplicates and postage lines.")
st.page_link("views/about.py", label="What was cleaned, and why", icon=":material/arrow_forward:")

# ----------------------------------------------------------------------------- assumptions
st.subheader("Recommended actions")
with st.expander("⚙️ Adjust the estimates"):
    s1, s2 = st.columns(2)
    winback = s1.slider("Share of at-risk customers won back", 0.0, 0.5, 0.10, 0.01, format="percent",
                        help="If this share of 'At risk' customers returned and spent what they spent last year.")
    uplift = s2.slider("Extra new customers ordering again next month (points)", 0.0, 0.15, 0.05, 0.01, format="percent",
                       help=f"Today {m1.mean():.0%} of new customers order again the next month. Each extra one is assumed "
                            f"to place one more average order ({ui.money(aov, sym)}).")
    st.caption("Estimates, not forecasts. They show the size of each opportunity under the assumptions above.")

winback_value = winback * at_risk_rev
second_order_value = uplift * new_customers * aov

# ----------------------------------------------------------------------------- actions
actions = [
    dict(n=1, title=f"Win back {at_risk_n:,} customers who have gone quiet", priority="High", impact=3, effort=1,
         short=f"≈ {ui.money(winback_value, sym)} a year",
         finding=f"{at_risk_n:,} customers used to order often but have not ordered recently ('At risk').",
         evidence=f"They brought in {ui.money(at_risk_rev, sym)} this year ({at_risk_rev / full[col].sum():.0%} of revenue).",
         action="Personal win-back offer from account managers, starting with the highest spenders.",
         estimate=f"≈ {ui.money(winback_value, sym)} a year if {winback:.0%} return at last year's spend.",
         measure="Share of at-risk customers ordering again within 90 days.", page="views/customers.py", link="At-risk customers"),
    dict(n=2, title="Turn first orders into second orders", priority="High", impact=3, effort=2,
         short=f"≈ {ui.money(second_order_value, sym)}",
         finding=f"Only {m1.mean():.0%} of new customers order again the following month (range {m1.min():.0%}–{m1.max():.0%}).",
         evidence=f"{new_customers:,} customers placed their first order between January and November.",
         action="Automatic follow-up after the first order: reorder reminder plus an offer on related products.",
         estimate=f"≈ {ui.money(second_order_value, sym)} if {uplift * 100:.0f} more in every 100 new customers place one more order.",
         measure="Next-month return rate of each new-customer group.", page="views/customers.py", link="Cohort retention"),
    dict(n=3, title="Protect markets that depend on one customer", priority="High", impact=3, effort=1,
         short=f"{ui.money(top_accounts.sum(), sym)} at risk",
         finding=f"In {', '.join(concentrated.index)} a single customer is at least half of the country's revenue.",
         evidence=f"Those {len(concentrated)} accounts are worth {ui.money(top_accounts.sum(), sym)} together.",
         action="Named account manager and a yearly account plan for each; find a second customer in each market.",
         estimate=f"Protects {ui.money(top_accounts.sum(), sym)} resting on {len(concentrated)} relationships.",
         measure="Largest account's share of each market, quarterly.", page="views/markets.py", link="Market concentration"),
    dict(n=4, title="Time campaigns for Tue–Thu mornings", priority="Medium", impact=2, effort=1,
         short=f"{peak_share:.0%} of revenue in that window",
         finding="Orders come during office hours on weekdays, and never on Saturday.",
         evidence=f"Tuesday to Thursday, 10:00–13:00 alone brings {peak_share:.0%} of revenue.",
         action="Schedule emails and promotions for Tuesday–Thursday mornings; skip weekends.",
         estimate="Not estimated: needs campaign results to measure the lift.",
         measure="Open and order rates by send time, compared with today.", page="views/performance.py", link="Ordering pattern"),
    dict(n=5, title="Review the long tail of products", priority="Medium", impact=2, effort=2,
         short=f"{len(tail) / len(p):.0%} of products = 20% of revenue",
         finding=f"{len(tail):,} of {len(p):,} products ({len(tail) / len(p):.0%}) together bring only 20% of revenue.",
         evidence=f"Meanwhile {metrics.share_for(p, 0.8):.0%} of products bring 80%.",
         action="Review slow sellers each season; discontinue or bundle those with few customers.",
         estimate="Not estimated: stock and catalogue costs are not in the data.",
         measure="Revenue per product listed; stock tied up in slow sellers.", page="views/products.py", link="Product concentration"),
    dict(n=6, title="Record a customer on every order", priority="Medium", impact=2, effort=2,
         short="≈ 1 in 6 sales untracked",
         finding="About a sixth of sales value in the original data had no customer number (from the cleaning step).",
         evidence="Those sales cannot be used for retention, segments or win-back, so this dashboard leaves them out.",
         action="Make the customer number mandatory at checkout and for phone orders.",
         estimate="Not a revenue estimate: it makes every other action measurable.",
         measure="Share of orders with a customer number, monthly.", page="views/about.py", link="What was cleaned"),
    dict(n=7, title="No action needed on currency", priority="Low", impact=1, effort=1,
         short=f"≤ {fx_max:.1%} effect",
         finding=f"Exchange-rate moves changed monthly euro revenue by at most {fx_max:.1%}.",
         evidence="Growth looks the same at a fixed rate as at real rates.",
         action="Keep reporting in pounds and euros; revisit only if the pound moves sharply.",
         estimate="Saves effort: hedging or repricing would not be worth it at this size.",
         measure="Monthly currency effect on the Revenue & currency page.", page="views/currency.py", link="Currency check"),
]
BADGE = {"High": ":red-badge[High]", "Medium": ":orange-badge[Medium]", "Low": ":gray-badge[Low]"}

left, right = st.columns([3, 2], gap="large")
with left:
    for act in actions:
        with st.expander(f"{BADGE[act['priority']]} **{act['n']}. {act['title']}** · {act['short']}"):
            st.markdown(f"**What we found:** {act['finding']}  \n"
                        f"**Evidence:** {act['evidence']}  \n"
                        f"**What to do:** {act['action']}  \n"
                        f"**Estimated impact:** {act['estimate']}  \n"
                        f"**How to measure it:** {act['measure']}")
            st.page_link(act["page"], label=f"Evidence: {act['link']}", icon=":material/arrow_forward:")
    ui.explain("Open any line for the evidence, the action and how to measure it.")

with right:
    mat = pd.DataFrame(actions)
    jitter = {1: (-0.12, 0.10), 3: (0.12, -0.10), 4: (-0.12, 0.0), 5: (0.12, 0.0), 6: (-0.12, 0.08)}
    fig = go.Figure()
    fig.add_shape(type="rect", x0=0.5, x1=1.5, y0=2.5, y1=3.5, fillcolor="#e9f4ee", line_width=0, layer="below")
    fig.add_annotation(x=0.55, y=3.45, text="Quick wins", showarrow=False, xanchor="left", font=dict(color=charts.TEAL, size=12))
    for _, r in mat.iterrows():
        dx, dy = jitter.get(r["n"], (0, 0))
        fig.add_scatter(x=[r["effort"] + dx], y=[r["impact"] + dy], mode="markers+text", text=[str(r["n"])],
                        textfont=dict(color="white", size=13),
                        marker=dict(size=28, color={"High": charts.NAVY, "Medium": charts.GOLD, "Low": charts.GREY}[r["priority"]]),
                        hovertemplate=f"{r['n']}. {r['title']}<extra></extra>", showlegend=False)
    fig.update_xaxes(range=[0.5, 2.5], tickvals=[1, 2], ticktext=["Low effort", "Medium effort"], title=None)
    fig.update_yaxes(range=[0.5, 3.5], tickvals=[1, 2, 3], ticktext=["Low", "Medium", "High impact"], title=None, showgrid=False)
    fig.update_layout(title="Impact vs effort")
    st.plotly_chart(charts.style(fig, 330, legend=False), config=charts.CONFIG, width="stretch")
    ui.explain("Numbers match the list. Impact and effort are my judgment.")

plan = mat[["n", "priority", "title", "finding", "evidence", "action", "estimate", "measure"]].rename(
    columns={"n": "#", "title": "action_item", "action": "what_to_do", "measure": "how_to_measure"})
st.download_button("⬇️ Download the action plan (CSV)", plan.to_csv(index=False).encode(), file_name="action_plan.csv",
                   mime="text/csv", help="All seven actions with findings, estimates and measures, ready to share.")

ui.tech(
    f"""
- This page always uses the **full year** (Dec 2010 – Nov 2011) so recommendations don't shift with filters; only the currency setting applies.
- Every number is calculated live from `sales_clean.parquet`, except the share of sales without a customer number, which comes from the cleaning step.
- **Win-back estimate** = chosen share × revenue of the 'At risk' segment this year ({ui.money(at_risk_rev, sym)}).
- **Second-order estimate** = extra return rate × first-time customers Jan–Nov ({new_customers:,}) × average order value ({ui.money(aov, sym)}).
- **Concentration** = countries outside the UK with ≥1% of revenue where the largest customer is ≥50% of the country.
- **Peak window** = Tuesday–Thursday, invoices timed 10:00–12:59. Impact/effort scores are a stated judgment, not a model.
"""
)
