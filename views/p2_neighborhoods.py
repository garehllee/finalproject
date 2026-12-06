"""Page 2: ZIP-code maps of each city -- who lived where, and how far reviews fell."""
import math

import altair as alt
import pandas as pd
import streamlit as st

from story_common import SECTORS, zip_data

z, demo, covid, shapes = zip_data()

st.title("Which neighborhoods lost the most?")
st.markdown(
    "Did the drop in Yelp activity hit some neighborhoods harder than others? Pick a city and a "
    "month to compare each ZIP code's reviews with its own busiest month of 2019."
)
st.info(
    "**How to read the map**\n"
    "- **Shapes** are ZIP codes. Their color shows who lives there (income or % minority), or how "
    "much COVID was spreading in that county that month.\n"
    "- **Circles** show how far that ZIP's reviews were below its busiest month of 2019. "
    "A **big circle means a big drop** (the largest = 100% gone), a tiny circle means almost back "
    "to normal. Blue circles mean the ZIP matched or beat its 2019 peak.\n"
    "- Hover over any ZIP for its numbers.",
    icon=":material/help:",
)

# ------------------------------------------------------------------ filters
c1, c2 = st.columns([1, 2])
city = c1.selectbox("City", sorted(z.metro.unique()), index=sorted(z.metro.unique()).index("Philadelphia"))
shade = c2.radio("Color ZIP codes by",
                 ["Median household income", "% minority residents", "COVID cases"], horizontal=True,
                 help="% minority = Black + Hispanic + Asian + Indigenous residents. COVID cases = new "
                      "cases that month per 100,000 people, for the whole county.")
months = sorted(z.month[z.month >= "2020-01"].unique())
month = st.select_slider("Month", options=months, value="2020-04",
                         format_func=lambda s: pd.Timestamp(s + "-01").strftime("%b %Y"))
month_name = pd.Timestamp(month + "-01").strftime("%B %Y")
sectors = st.multiselect("Types of business included", SECTORS, default=SECTORS)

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
BELOW, ABOVE = "Fewer reviews than 2019 peak", "Matched or beat 2019 peak"
d["direction"] = d["diff"].map(lambda v: BELOW if v < 0 else ABOVE)

dc = demo[demo.zip.isin(d.zip)].copy()
cv = covid[covid.ym == month][["fips", "cases_per_100k"]]
dc = dc.merge(cv, on="fips", how="left")
dc["cases_per_100k"] = dc.cases_per_100k.fillna(0)
d = d.merge(dc, on="zip")

if d.empty:
    st.info("No ZIP codes with enough 2019 reviews for this selection.")
    st.stop()

field, title, fmt, scheme, low, high = {
    "Median household income": ("median_household_income", "Median household income", "$,.0f", "greens",
                                "lowest-income", "highest-income"),
    "% minority residents": ("pct_minority", "% minority residents", ".0%", "purples",
                             "least diverse", "most diverse"),
    "COVID cases": ("cases_per_100k", f"New COVID cases per 100k, {month_name} (county)", ",.0f", "oranges",
                    "lowest-COVID", "highest-COVID"),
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
    alt.Tooltip("this_month:Q", title=f"Reviews, {month_name}"),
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
    size=alt.Size("size:Q", title="Drop vs. busiest 2019 month",
                  scale=alt.Scale(range=[4, 260], domain=[0, 1]),
                  legend=alt.Legend(orient="right", values=[0.25, 0.5, 0.75, 1], format=".0%")),
    color=alt.Color("direction:N", title=None,
                    scale=alt.Scale(domain=[BELOW, ABOVE],
                                    range=["#222222", "#1f9bd1"]),
                    legend=alt.Legend(orient="right", labelLimit=300)),
    tooltip=[alt.Tooltip("zip:N", title="ZIP")] + tips[1:],
).project(**proj)

# ------------------------------------------------------------------ headline (computed, so it fits any filter)
tot = d.this_month.sum() / d.peak_2019.sum() - 1
st.markdown(f"#### {city}, {month_name}: reviews were {abs(tot):.0%} {'below' if tot < 0 else 'above'} "
            f"the ZIP codes' busiest 2019 months")
groups = None
if d[field].nunique() >= 4:
    d["group"] = pd.qcut(d[field].rank(method="first"), 4,
                         labels=["Lowest quarter", "2nd quarter", "3rd quarter", "Highest quarter"])
    groups = d.groupby("group", observed=True).agg(change=("pct", "median"), n=("zip", "size"),
                                                   lo=(field, "min"), hi=(field, "max")).reset_index()
    a, b = groups.change.iloc[0], groups.change.iloc[-1]
    diff_pts = abs(a - b) * 100
    if diff_pts < 5:
        verdict = f"about the same drop as the {high} quarter"
    else:
        verdict = f"a {'bigger' if a < b else 'smaller'} drop than the {high} quarter"
    st.markdown(
        f"The {low} quarter of ZIPs had **{verdict}** "
        f"(typical ZIP: {a:+.0%} vs. {b:+.0%} compared with its busiest 2019 month).")
elif shade == "COVID cases":
    st.markdown("This city's ZIPs fall in too few counties to compare by COVID rate this month.")

st.altair_chart((areas + circles).properties(width=W, height=H), width="content")
st.caption("ZIPs with fewer than 5 reviews in their busiest 2019 month are hidden; a few reviews "
           "either way would swing their percentages wildly.")

if groups is not None:
    st.subheader(f"Drop in reviews, by {shade.lower()}")
    st.markdown(f"ZIP codes in {city} split into four equal-sized groups by {shade.lower()}. "
                "Each bar is how far the typical (median) ZIP in that group fell below its busiest 2019 "
                "month; longer bar = bigger drop.")
    groups["range"] = groups.apply(
        lambda r: f"{format(r.lo, fmt.replace('$', '')) if '$' not in fmt else '$' + format(r.lo, ',.0f')}"
                  f" – {format(r.hi, fmt.replace('$', '')) if '$' not in fmt else '$' + format(r.hi, ',.0f')}",
        axis=1)
    groups["drop"] = -groups.change
    q = alt.Chart(groups).mark_bar(color="#555", cornerRadiusEnd=4, height=24).encode(
        y=alt.Y("group:N", sort=None, title=None, axis=alt.Axis(labelFontSize=12)),
        x=alt.X("drop:Q", title=f"Typical drop in reviews vs. busiest 2019 month ({month_name})",
                axis=alt.Axis(format="%", tickCount=5),
                scale=alt.Scale(domain=[min(0, groups["drop"].min()), max(1, groups["drop"].max())])),
        tooltip=[alt.Tooltip("group:N", title="Group"), alt.Tooltip("range:N", title=shade),
                 alt.Tooltip("n:Q", title="ZIP codes"),
                 alt.Tooltip("change:Q", title="Typical change", format="+.0%")],
    )
    lab = q.mark_text(align="left", dx=6, color="#333", fontWeight="bold").encode(
        text=alt.Text("change:Q", format="+.0%"))
    st.altair_chart((q + lab).properties(height=190), width="stretch")
    st.caption("Hover a bar to see the range of values in that group. A pattern in one city and "
               "month is suggestive, not proof; see the notes below.")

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
