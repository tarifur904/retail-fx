"""One chart style for the whole dashboard (matches the portfolio: navy, gold, teal)."""
from __future__ import annotations

import plotly.graph_objects as go

NAVY, GOLD, TEAL, GREY, RED, LIGHT = "#14243a", "#d9a441", "#2a8c8c", "#9aa5b1", "#c0504d", "#dfe6ef"
SEGMENT_COLORS = {
    "Champions": NAVY, "Loyal": "#3b6a9a", "New or promising": TEAL,
    "Needs attention": GREY, "At risk": GOLD, "Hibernating": "#c9ced6",
}
BLUES = [[0, "#f3f6fa"], [0.35, "#9fc1df"], [0.7, "#3b6a9a"], [1, NAVY]]
# System fonts: Plotly measures legend and axis text before web fonts load, which clips labels.
FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"


def style(fig: go.Figure, height: int = 380, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        font=dict(family=FONT, size=13, color="#1f2d3d"),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(font=dict(family=FONT, size=13)),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.2, x=0, title=None),
    )
    if fig.layout.title.text:  # styling an empty title makes Plotly print "undefined"
        fig.update_layout(title=dict(font=dict(size=16, color=NAVY), x=0, xanchor="left"))
    else:
        fig.update_layout(margin=dict(t=30))
    fig.update_xaxes(showgrid=False, linecolor="#c9d3df", automargin=True)
    fig.update_yaxes(gridcolor="#e8edf3", zeroline=False, automargin=True)
    return fig


CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]}
