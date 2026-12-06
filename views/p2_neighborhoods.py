"""Page 2: ZIP-code maps of each city -- who lived where, and how far reviews fell."""
import math

import altair as alt
import pandas as pd
import streamlit as st

from story_common import SECTORS, zip_data

z, demo, covid, shapes = zip_data()

st.title("Which neighborhoods lost the most?")
st.markdown(
    "Each shape is a ZIP code, shaded by who lives there (or by local COVID cases). "
    "Each circle shows how far that ZIP's Yelp reviews in the chosen month were from its "
    "**busiest month of 2019**, as a percentage. Bigger circle = bigger % gap."
)

# ------------------------------------------------------------------ filters
c1, c2 = st.columns([1, 2])
city = c1.selectbox("City", sorted(z.metro.unique()), index=sorted(z.metro.unique()).index("Philadelphia"))
shade = c2.radio("Shade ZIP codes by",
                 ["Median household income", "% minority residents", "COVID cases"], horizontal=True)
months = sorted(z.month[z.month >= "2020-01"].unique())
month = st.select_slider("Month", options=months, value="2020-04")
sectors = st.multiselect("Businesses included", SECTORS, default=SECTORS)

# ------------------------------------------------------------------ data for this city + month
zc = z[(z.metro == city) & z.sector.isin(sectors)]
per = zc.groupby(["zip", "month"]).reviews.sum().unstack(fill_value=0)
peak19 = per[[c for c in per.columns if c.startswith("2019")]].max(axis=1)
now = per[month] if month in per.columns else 0
d = pd.DataFrame({"peak_2019": peak19, "this_month": now}).reset_index()
d = d[d.peak_2019 >= 5]  # ZIPs with almost no 2019 reviews make meaningless circles
d["diff"] = d.this_month - d.peak_2019
d["pct"] = d["diff"] / d.peak_2019
d["size"] = d.pct.abs().clip(upper=1)  # fixed 0-100% scale, so circles compare across months/cities
d["direction"] = d["diff"].map(lambda v: "Below 2019 peak" if v < 0 else "At/above 2019 peak")

dc = demo[demo.zip.isin(d.zip)].copy()
cv = covid[covid.ym == month][["fips", "cases_per_100k"]]
dc = dc.merge(cv, on="fips", how="left")
dc["cases_per_100k"] = dc.cases_per_100k.fillna(0)
d = d.merge(dc, on="zip")

if d.empty:
    st.info("No ZIP codes with enough 2019 reviews for this selection.")
    st.stop()

field, title, fmt, scheme = {
    "Median household income": ("median_household_income", "Median household income", "$,.0f", "greens"),
    "% minority residents": ("pct_minority", "% minority (Black, Indigenous, Hispanic, Asian)", ".0%", "purples"),
    "COVID cases": ("cases_per_100k", f"New COVID cases per 100k ({month}, county)", ",.0f", "oranges"),
}[shade]

feats = [f for f in shapes["features"] if f["properties"]["zip"] in set(d.zip)]
geo = alt.Data(values=feats, format=alt.DataFormat(type="json"))
lookup_cols = ["zip", field, "median_household_income", "pct_minority", "cases_per_100k",
               "peak_2019", "this_month", "diff", "pct"]
tips = [
    alt.Tooltip("properties.zip:N", title="ZIP"),
    alt.Tooltip("median_household_income:Q", title="Median income", format="$,.0f"),
    alt.Tooltip("pct_minority:Q", title="% minority", format=".0%"),
    alt.Tooltip("cases_per_100k:Q", title="COVID cases /100k (county)", format=",.0f"),
    alt.Tooltip("peak_2019:Q", title="Reviews, busiest month 2019"),
    alt.Tooltip("this_month:Q", title=f"Reviews, {month}"),
    alt.Tooltip("pct:Q", title="% change vs 2019 peak", format="+.0%"),
    alt.Tooltip("diff:Q", title="Difference (reviews)", format="+,"),
]
W, H = 820, 620


def mercator_frame(lat, lon, pad=0.92):
    """center + scale so the given points fill a W x H mercator map."""
    lat_lo, lat_hi = lat.quantile(0.02), lat.quantile(0.98)
    lon_lo, lon_hi = lon.quantile(0.02), lon.quantile(0.98)
    my = lambda p: math.log(math.tan(math.pi / 4 + math.radians(p) / 2))
    dx = max(math.radians(lon_hi - lon_lo), 1e-3)
    dy = max(my(lat_hi) - my(lat_lo), 1e-3)
    mid = (my(lat_hi) + my(lat_lo)) / 2
    lat_c = math.degrees(2 * math.atan(math.exp(mid)) - math.pi / 2)
    return [(lon_lo + lon_hi) / 2, lat_c], pad * min(W / dx, H / dy)


center, scale = mercator_frame(d.lat, d.lon)
proj = dict(type="mercator", center=center, scale=scale, translate=[W / 2, H / 2])
areas = alt.Chart(geo).mark_geoshape(stroke="white", strokeWidth=0.6).encode(
    color=alt.Color(f"{field}:Q", title=title, scale=alt.Scale(scheme=scheme),
                    legend=alt.Legend(orient="right", format=fmt, gradientLength=200, titleLimit=300)),
    tooltip=tips,
).transform_lookup(lookup="properties.zip", from_=alt.LookupData(d, "zip", lookup_cols[1:])
                   ).project(**proj)

circles = alt.Chart(d).mark_circle(stroke="white", strokeWidth=0.6, opacity=0.7).encode(
    longitude="lon:Q", latitude="lat:Q",
    size=alt.Size("size:Q", title="% away from 2019 peak",
                  scale=alt.Scale(range=[4, 260], domain=[0, 1]),
                  legend=alt.Legend(orient="right", values=[0.25, 0.5, 0.75, 1], format=".0%")),
    color=alt.Color("direction:N", title=None,
                    scale=alt.Scale(domain=["Below 2019 peak", "At/above 2019 peak"],
                                    range=["#222222", "#1f9bd1"]),
                    legend=alt.Legend(orient="right")),
    tooltip=[alt.Tooltip("zip:N", title="ZIP")] + tips[1:],
).project(**proj)

st.altair_chart((areas + circles).properties(width=W, height=H), width="content")

below = (d["diff"] < 0).mean()
tot = d.this_month.sum() / d.peak_2019.sum() - 1
st.caption(
    f"{city}, {pd.Timestamp(month + '-01'):%B %Y}: {len(d)} ZIP codes shown; {below:.0%} were below "
    f"their busiest 2019 month, and together they had {tot:+.0%} reviews compared with the sum of "
    "their 2019 peaks. ZIPs with fewer than 5 reviews in their busiest 2019 month are hidden."
)

with st.expander("Is shading related to the size of the drop? (this city, this month)"):
    d["% change vs 2019 peak"] = d.pct
    sc = alt.Chart(d).mark_circle(size=60, opacity=0.6, color="#555").encode(
        x=alt.X(f"{field}:Q", title=title, axis=alt.Axis(format=fmt)),
        y=alt.Y("% change vs 2019 peak:Q", axis=alt.Axis(format="%")),
        tooltip=[alt.Tooltip("zip:N", title="ZIP")] + tips[1:],
    )
    st.altair_chart(sc + sc.transform_regression(field, "% change vs 2019 peak").mark_line(color="#d62728"),
                    width="stretch")
    st.caption("Each dot is a ZIP code; the red line is a simple linear trend. A correlation in one "
               "city and month is suggestive, not proof (see the notes below).")

with st.expander("About the data on this page"):
    st.markdown(
        "- **Income and race/ethnicity**: U.S. Census American Community Survey 2015–2019, by ZIP "
        "code (ZCTA). *% minority* = Black + Hispanic + Asian + American Indian/Alaska Native; "
        "the Indigenous share comes from the 2010 Census because the ACS extract lacks it. People "
        "counted in two groups (e.g. Black and Hispanic) are counted twice, capped at 100%.\n"
        "- **COVID cases**: New York Times county data, new cases in the selected month per "
        "100,000 residents. No consistent ZIP-level source exists for all 10 cities, so every ZIP "
        "shows its county's rate.\n"
        "- **Reviews** are not sales: Yelp reviewers skew affluent, and a ZIP's drop can reflect "
        "visitors staying away as much as residents. These are neighborhood patterns, not facts "
        "about individual owners or customers."
    )
