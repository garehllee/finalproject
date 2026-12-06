"""Page 2: ZIP-code maps of each city -- who lived where, and how far reviews fell."""
import math

import altair as alt
import pandas as pd
import streamlit as st

from story_common import SECTORS, zip_data

z, demo, covid, shapes = zip_data()

st.title("Did the drop in Yelp activity hit some neighborhoods harder than others?")
st.markdown(
    "Pick a city or view all 10 at once. Select a month to compare each ZIP code’s "
    "reviews with its busiest month of 2019. Color the map by median income, COVID-19 cases, "
    "or the racial and ethnic makeup of residents to explore how those patterns line up "
    "with changes in review activity."
)

# ------------------------------------------------------------------ filters
ALL = "All cities"
cities = sorted(z.metro.unique())
c1, c2 = st.columns([1, 2])
city = c1.selectbox("City", [ALL] + cities, index=1 + cities.index("Philadelphia"),
                    help="'All cities' shows the 10 cities side by side, on the same color and "
                         "circle scales, so they can be compared directly.")
shade = c2.radio("Color ZIP codes by",
                 ["Median household income", "% minority residents", "COVID cases"],
                 help="% minority = Black + Hispanic + Asian + Indigenous residents. COVID cases = new "
                      "cases that month per 100,000 people, for the whole county.")
sectors = st.multiselect("Types of business included", SECTORS, default=SECTORS)
months = sorted(z.month[z.month >= "2020-01"].unique())
month = st.select_slider("Month", options=months, value="2020-04",
                         format_func=lambda s: pd.Timestamp(s + "-01").strftime("%b %Y"))
month_name = pd.Timestamp(month + "-01").strftime("%B %Y")
show = cities if city == ALL else [city]
place = "All 10 cities" if city == ALL else city

# ------------------------------------------------------------------ data for the chosen cities + month
zc = z[z.metro.isin(show) & z.sector.isin(sectors)]
per = zc.groupby(["zip", "month"]).reviews.sum().unstack(fill_value=0)
peak19 = per[[c for c in per.columns if c.startswith("2019")]].max(axis=1)
now = per[month] if month in per.columns else 0
d = pd.DataFrame({"peak_2019": peak19, "this_month": now}).reset_index()
d = d[d.peak_2019 >= 5]  # ZIPs with almost no 2019 reviews make meaningless circles
d["diff"] = d.this_month - d.peak_2019
d["pct"] = d["diff"] / d.peak_2019
d["size"] = d.pct.abs().clip(upper=1)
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

field, map_label, fmt, scheme, group_label = {
    "Median household income": (
        "median_household_income", "Median household income", "$,.0f", "greens", "income"),
    "% minority residents": (
        "pct_minority", "% minority residents", ".0%", "purples", "% minority"),
    "COVID cases": (
        "cases_per_100k", "County COVID-19 cases per 100,000", ",.0f", "oranges", "COVID rate"),
}[shade]

lookup_cols = ["median_household_income", "pct_minority", "cases_per_100k",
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

# One color scale and one circle scale for every panel, so cities are comparable.
color_scale = alt.Scale(scheme=scheme, domain=[float(d[field].min()), float(d[field].max())])
stroke_scale = alt.Scale(domain=[BELOW, ABOVE], range=["#4a4a4a", "#1f6fb4"])


def mercator_frame(lat, lon, W, H, pad=0.92):
    """center + scale so the given points fill a W x H mercator map."""
    lat_lo, lat_hi = lat.quantile(0.02), lat.quantile(0.98)
    lon_lo, lon_hi = lon.quantile(0.02), lon.quantile(0.98)
    my = lambda p: math.log(math.tan(math.pi / 4 + math.radians(p) / 2))
    dx = max(math.radians(lon_hi - lon_lo), 1e-3)
    dy = max(my(lat_hi) - my(lat_lo), 1e-3)
    mid = (my(lat_hi) + my(lat_lo)) / 2
    lat_c = math.degrees(2 * math.atan(math.exp(mid)) - math.pi / 2)
    return [(lon_lo + lon_hi) / 2, lat_c], pad * min(W / dx, H / dy)


def city_map(dd, W, H, max_circle, title=None, lg="right"):
    """ZIP shapes colored by `field`, with see-through outlined circles sized by the % drop."""
    feats = [f for f in shapes["features"] if f["properties"]["zip"] in set(dd.zip)]
    center, scale = mercator_frame(dd.lat, dd.lon, W, H)
    proj = dict(type="mercator", center=center, scale=scale, translate=[W / 2, H / 2])
    areas = alt.Chart(alt.Data(values=feats, format=alt.DataFormat(type="json"))).mark_geoshape(
        stroke="white", strokeWidth=0.5).encode(
        color=alt.Color(f"{field}:Q", title=map_label, scale=color_scale,
                        legend=alt.Legend(orient=lg, format=fmt, gradientLength=200, titleLimit=300)),
        tooltip=tips,
    ).transform_lookup(lookup="properties.zip", from_=alt.LookupData(dd, "zip", lookup_cols)
                       ).project(**proj)
    # circle style: pale, see-through fill with a thin dark outline, like a proportional-symbol map
    circles = alt.Chart(dd).mark_circle(fill="#f4f4f4", fillOpacity=0.55, strokeWidth=1.1,
                                        strokeOpacity=0.9).encode(
        longitude="lon:Q", latitude="lat:Q",
        size=alt.Size("size:Q", title="Change from 2019 peak",
                      scale=alt.Scale(range=[2, max_circle], domain=[0, 1]),
                      legend=alt.Legend(orient=lg, values=[0.25, 0.5, 0.75, 1], format=".0%",
                                        symbolFillColor="#c9c9c9", symbolStrokeColor="#4a4a4a",
                                        symbolStrokeWidth=1.1, symbolOpacity=1)),
        stroke=alt.Stroke("direction:N", scale=stroke_scale, legend=None),
        order=alt.Order("size:Q", sort="descending"),  # small circles drawn on top of big ones
        tooltip=[alt.Tooltip("zip:N", title="ZIP")] + tips[1:],
    ).project(**proj)
    ch = (areas + circles).properties(width=W, height=H)
    return ch.properties(title=title) if title else ch


# ------------------------------------------------------------------ headline (computed, so it fits any filter)
tot = d.this_month.sum() / d.peak_2019.sum() - 1
st.header(f"{place} · {month_name}")
if tot == 0:
    finding = "Total reviews matched the combined 2019 peaks for the ZIP codes shown."
else:
    finding = (
        f"Reviews were **{abs(tot):.0%}** {'below' if tot < 0 else 'above'} the combined "
        "2019 peaks for the ZIP codes shown."
    )


def quarters(s):
    """within-city quarter (1-4) of a value; NaN when a city has too few distinct values."""
    if s.nunique() < 4:
        return pd.Series(float("nan"), index=s.index)
    return pd.qcut(s.rank(method="first"), 4, labels=False) + 1


quarter_names = {
    number: f"{rank} {group_label} quarter"
    for number, rank in enumerate(("Lowest", "2nd", "3rd", "Highest"), start=1)
}
d["q"] = d.groupby("metro")[field].transform(quarters)
groups = None
if d.q.notna().sum() >= 8:
    g = d.dropna(subset=["q"])
    groups = g.groupby("q").agg(change=("pct", "median"), n=("zip", "size"),
                                median_value=(field, "median"),
                                lo=(field, "min"), hi=(field, "max")).reset_index()
    groups["group"] = groups.q.map(quarter_names)
    a, b = groups.change.iloc[0], groups.change.iloc[-1]
    finding += (
        f" In the {quarter_names[1].lower()}, the typical ZIP code was **{a:+.0%}** "
        f"relative to its 2019 peak, compared with **{b:+.0%}** in the "
        f"{quarter_names[4].lower()}."
    )
elif shade == "COVID cases":
    finding += " These ZIP codes cover too few counties to compare by COVID-19 rate this month."

st.html("""
<style>
.st-key-neighborhood_finding [data-testid="stMarkdown"] p {
    line-height: 1.4;
}
</style>
""")
with st.container(key="neighborhood_finding"):
    st.markdown(finding)

if city == ALL:
    panels = []
    for c in cities:
        dd = d[d.metro == c]
        if len(dd) >= 3:
            ch = dd.this_month.sum() / dd.peak_2019.sum() - 1
            panels.append(city_map(dd, 280, 240, 260, title=alt.Title(c, subtitle=f"{ch:+.0%} vs. 2019 peak"), lg="bottom"))
    st.altair_chart(alt.concat(*panels, columns=3).resolve_scale(color="shared", size="shared")
                    .configure_view(stroke=None), use_container_width=False)
else:
    st.altair_chart(city_map(d, 820, 620, 1100).configure_view(stroke=None), use_container_width=False)

st.markdown(
    f"ZIP color shows {map_label.lower()}. Larger circles show a bigger change from the 2019 peak. "
    "Gray outlines mark declines. Blue outlines mark ZIP codes that matched or exceeded their peak. "
    "ZIP codes needed at least five reviews in their busiest month of 2019 to appear."
)

if groups is not None:
    st.header(f"Review activity by {shade.lower()}")
    st.markdown(
        f"ZIP codes are split into four groups by {shade.lower()}"
        + (", ranked within each city" if city == ALL else "")
        + ". Each bar shows how the median ZIP code in that group compared with its 2019 peak."
    )
    money = "$" in fmt
    f = lambda v: f"${v:,.0f}" if money else format(v, fmt)
    groups["range"] = groups.apply(lambda r: f"{f(r.lo)} – {f(r.hi)}", axis=1)
    groups["drop"] = -groups.change
    q = alt.Chart(groups).encode(
        y=alt.Y("group:N", sort=list(quarter_names.values()), title=None, axis=alt.Axis(labelFontSize=12, labelLimit=210)),
        x=alt.X("drop:Q", title=f"Typical drop in reviews vs. busiest 2019 month ({month_name})",
                axis=alt.Axis(format="%", tickCount=5),
                scale=alt.Scale(domain=[min(0, groups["drop"].min()), max(1, groups["drop"].max())])),
        tooltip=[alt.Tooltip("group:N", title="Group"), alt.Tooltip("range:N", title=shade),
                 alt.Tooltip("n:Q", title="ZIP codes"),
                 alt.Tooltip("change:Q", title="Typical change", format="+.0%")],
    )
    bars = q.mark_bar(cornerRadiusEnd=4, height=24).encode(
        color=alt.Color("median_value:Q", scale=color_scale, legend=None)
    )
    lab = q.mark_text(align="left", dx=6, color="#333", fontWeight="bold").encode(
        text=alt.Text("change:Q", format="+.0%"))
    st.altair_chart((bars + lab).properties(height=190), use_container_width=True)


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
