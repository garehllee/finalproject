"""Page 1: Yelp reviews vs. population (data built by prep_data.py)."""
import math
from pathlib import Path

import altair as alt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent.parent / "dataset"
RED = "#d62728"

# ---------------------------------------------------------------- data
@st.cache_data
def load_data():
    metro = pd.read_csv(DATA / "processed" / "metro_reviews.csv")
    county = pd.read_csv(DATA / "processed" / "county_reviews.csv")
    return metro, county


metro, county = load_data()


def per_1k(df, restaurants_only):
    prefix = "restaurant_" if restaurants_only else ""
    df = df.copy()
    df["shown_reviews"] = df[f"{prefix}reviews"]
    df["shown_businesses"] = df[f"{prefix}businesses"]
    df["reviews_per_1k"] = df.shown_reviews / df.population * 1000
    return df


# ---------------------------------------------------------------- header + filters
st.title("Who leaves Yelp reviews?")
st.markdown(
    "Big cities get more reviews simply because more people live there. Dividing "
    "by population shows which places review **more than their size predicts**. "
    "This analysis uses a filtered Yelp dataset covering 10 selected U.S. metro areas, "
    "not the full Yelp dataset."
)

scope = st.radio("Businesses", ["All businesses", "Restaurants only"], horizontal=True)
restaurants_only = scope == "Restaurants only"

metro_df = per_1k(metro, restaurants_only)
county_df = per_1k(county, restaurants_only)

top = metro_df.sort_values("reviews_per_1k", ascending=False).iloc[0]
low = metro_df.sort_values("reviews_per_1k").iloc[0]
c1, c2, c3 = st.columns(3)
c1.metric("Reviews in these 10 metros", f"{metro_df.shown_reviews.sum():,.0f}")
c2.metric(f"Most reviews per resident — {top.metro}", f"{top.reviews_per_1k:,.0f} per 1,000")
c3.metric(f"Fewest reviews per resident — {low.metro}", f"{low.reviews_per_1k:,.0f} per 1,000")

# ---------------------------------------------------------------- 1. national map
st.subheader("Reviews per 1,000 residents, by metro area")

metro_options = sorted(metro.metro)
if "metro_choice" not in st.session_state:
    st.session_state["metro_choice"] = "Philadelphia"


def select_metro_from_map():
    points = st.session_state["metro_map"].selection.get("points", [])
    if points:
        selected_metro = points[0].get("customdata", [None])[0]
        if selected_metro in metro_options:
            st.session_state["metro_choice"] = selected_metro


size_max_metro = metro_df.reviews_per_1k.max()
size_ref = 2 * size_max_metro / 60**2
legend_sizes = [size for size in (200, 400, 600, 800) if size <= size_max_metro]
legend_items = "".join(
    '<span style="display:inline-flex;align-items:center;gap:6px;white-space:nowrap;">'
    f'<span aria-hidden="true" style="display:inline-block;width:{44 * math.sqrt(size / size_max_metro):.0f}px;'
    f'height:{44 * math.sqrt(size / size_max_metro):.0f}px;border-radius:50%;'
    'background:#d62728;opacity:0.6;border:1px solid #fff;"></span>'
    f"{size}</span>"
    for size in legend_sizes
)
st.markdown(
    '<div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap;">'
    '<strong>Bubble size: reviews per 1,000 residents</strong>'
    f"{legend_items}</div>",
    unsafe_allow_html=True,
)
map_figure = go.Figure(
    go.Scattergeo(
        lon=metro_df.lon,
        lat=metro_df.lat,
        text=metro_df.metro,
        customdata=metro_df[
            ["metro", "reviews_per_1k", "shown_reviews", "shown_businesses", "population", "counties"]
        ].to_numpy(),
        mode="markers+text",
        textposition="top center",
        textfont=dict(size=11, color="#333"),
        marker=dict(
            size=metro_df.reviews_per_1k,
            sizemode="area",
            sizeref=size_ref,
            color=RED,
            opacity=0.6,
            line=dict(color="white", width=1.5),
        ),
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Reviews per 1,000 residents: %{customdata[1]:,.0f}<br>"
            "Reviews: %{customdata[2]:,.0f}<br>"
            "Businesses: %{customdata[3]:,.0f}<br>"
            "Population (2018): %{customdata[4]:,.0f}<br>"
            "Counties: %{customdata[5]}<extra></extra>"
        ),
        showlegend=False,
    )
)
map_figure.update_geos(
    scope="usa",
    projection_type="albers usa",
    showland=True,
    landcolor="#f4f4f4",
    showsubunits=True,
    subunitcolor="#9a9a9a",
    showlakes=False,
    bgcolor="rgba(0,0,0,0)",
)
map_figure.update_layout(
    height=520,
    margin=dict(l=0, r=0, t=10, b=20),
    paper_bgcolor="rgba(0,0,0,0)",
    clickmode="event+select",
    dragmode=False,
)
st.plotly_chart(
    map_figure,
    use_container_width=True,
    on_select=select_metro_from_map,
    selection_mode="points",
    key="metro_map",
    config={"scrollZoom": False, "doubleClick": False, "displayModeBar": False},
)
st.caption("Coverage: filtered Yelp data for 10 selected U.S. metro areas, not a nationwide sample.")
st.caption(
    "Click a metro bubble to see its breakdown below, or hover for exact values."
)

# ---------------------------------------------------------------- 2. metro breakdown
st.subheader("Where does each metro’s review activity come from?")
metro_choice = st.columns([1, 3])[0].selectbox(
    "Metro area", metro_options, key="metro_choice"
)
sel = county_df[county_df.metro == metro_choice].copy()
selected = metro_df.set_index("metro").loc[metro_choice]
others = metro_df[metro_df.metro != metro_choice]
others_reviews = others.shown_reviews.sum()
others_businesses = others.shown_businesses.sum()
others_population = others.population.sum()

st.markdown(
    "A metro’s review rate depends on how many Yelp businesses it has per resident "
    "and how many reviews each business gets on average."
)
for column, label, value, benchmark in zip(
    st.columns(3),
    ["Reviews per 1,000 residents", "Yelp businesses per 1,000 residents", "Reviews per Yelp business"],
    [selected.reviews_per_1k, 1000 * selected.shown_businesses / selected.population,
     selected.shown_reviews / selected.shown_businesses],
    [1000 * others_reviews / others_population, 1000 * others_businesses / others_population,
     others_reviews / others_businesses],
):
    column.metric(label, f"{value:,.1f}", delta=f"{value - benchmark:+,.1f} vs. others")
st.caption("Benchmarks pool the other nine sampled metros using the same business filter.")

if len(sel) > 1:
    sel["county_label"] = sel.county + ", " + sel.state
    sel["review_share"] = sel.shown_reviews / sel.shown_reviews.sum()
    sel["population_share"] = sel.population / sel.population.sum()
    sel["gap"] = 100 * (sel.review_share - sel.population_share)
    sel = sel.sort_values("gap", ascending=False)
    leading = sel.iloc[0]
    st.markdown(
        f"**{leading.county_label}** accounts for **{leading.review_share:.1%}** of Yelp "
        f"reviews and **{leading.population_share:.1%}** of residents in the sampled metro counties."
    )
    st.caption("Bars to the right show counties whose review share exceeds their population share.")
    gap_chart = alt.Chart(sel).mark_bar(size=19).encode(
        y=alt.Y("county_label:N", title=None, sort=sel.county_label.tolist(),
                axis=alt.Axis(labelLimit=230)),
        x=alt.X("gap:Q", title="Review share minus population share (percentage points)"),
        color=alt.condition("datum.gap >= 0", alt.value(RED), alt.value("#5488a4")),
        tooltip=[
            alt.Tooltip("county_label:N", title="County"),
            alt.Tooltip("review_share:Q", title="Share of metro reviews", format=".1%"),
            alt.Tooltip("population_share:Q", title="Share of metro population", format=".1%"),
            alt.Tooltip("gap:Q", title="Difference (percentage points)", format="+.1f"),
            alt.Tooltip("shown_reviews:Q", title="Reviews", format=","),
            alt.Tooltip("population:Q", title="Population (2018)", format=","),
        ],
    ).properties(height=alt.Step(28))
    st.altair_chart(gap_chart, use_container_width=True)
else:
    st.caption(f"The {metro_choice} sample covers one county, {sel.iloc[0].county}.")

st.caption(
    "Reviews are counted where the business is located. County coverage includes "
    "counties with at least 25 Yelp businesses in the dataset."
)

with st.expander(f"Data table — {metro_choice} counties"):
    table = sel[["county", "state", "shown_businesses", "shown_reviews", "population",
                 "reviews_per_1k", "median_income"]].rename(columns={
        "county": "County", "state": "State", "shown_businesses": "Businesses",
        "shown_reviews": "Reviews", "population": "Population",
        "reviews_per_1k": "Reviews per 1,000", "median_income": "Median income",
    }).sort_values("Reviews per 1,000", ascending=False)
    st.dataframe(table, hide_index=True, width="stretch",
                 column_config={"Reviews per 1,000": st.column_config.NumberColumn(format="%.0f"),
                                "Median income": st.column_config.NumberColumn(format="$%d")})

st.caption(
    "Sources: Yelp Open Dataset (business `review_count`); 2018 county population and "
    "median household income (Census / USDA ERS). Edmonton is left out because it has "
    "no US census data."
)
