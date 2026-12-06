"""Page 1: how review activity collapsed and recovered, by business sector."""
import altair as alt
import pandas as pd
import streamlit as st

from story_common import FOOD, SECTOR_COLORS, SECTORS, monthly

m = monthly()
color = alt.Scale(domain=SECTORS, range=SECTOR_COLORS)

st.title("When the reviews stopped")
st.markdown(
    "Monthly Yelp reviews across the 10 U.S. metro areas in the dataset. Reviews are a "
    "stand-in for customer activity: when people stopped going out in spring 2020, they "
    "stopped reviewing too. Some sectors bounced back; others never did."
)

# ------------------------------------------------------------------ chart 1: reviews over time
st.subheader("Reviews per month, by business sector")

st.markdown("**Sectors shown**")
cols = st.columns(4)
picked = [s for i, s in enumerate(SECTORS)
          if cols[i % 4].checkbox(s, value=s in FOOD + ["Beauty & spas"], key=f"p1_{s}")]

months = sorted(m.month.unique())
c1, c2 = st.columns([3, 2])
start, end = c1.select_slider("Time range", options=months, value=("2018-01", months[-1]))
scale = c2.radio("Y axis", ["Number of reviews", "Indexed (2019 average = 100)"], horizontal=True)

if not picked:
    st.info("Tick at least one sector.")
else:
    t = m[m.sector.isin(picked)].groupby(["date", "month", "sector"], as_index=False).reviews.sum()
    if scale.startswith("Indexed"):
        base = t[t.month.str.startswith("2019")].groupby("sector").reviews.mean()
        t["value"] = t.reviews / t.sector.map(base) * 100
        ytitle = "Reviews (2019 monthly average = 100)"
    else:
        t["value"] = t.reviews
        ytitle = "Reviews per month"
    t = t[(t.month >= start) & (t.month <= end)]

    hover = alt.selection_point(fields=["date"], nearest=True, on="pointerover", empty=False)
    base = alt.Chart(t).encode(x=alt.X("date:T", title=None, axis=alt.Axis(format="%b %Y")))
    lines = base.mark_line(strokeWidth=2).encode(
        y=alt.Y("value:Q", title=ytitle),
        color=alt.Color("sector:N", scale=color, title="Sector", sort=SECTORS,
                        legend=alt.Legend(values=picked)),
    )
    rule = base.mark_rule(color="#888").encode(
        opacity=alt.condition(hover, alt.value(0.6), alt.value(0)),
        tooltip=[alt.Tooltip("date:T", title="Month", format="%B %Y")]
        + [alt.Tooltip(f"{s}:Q", title=s, format=",.0f") for s in picked],
    ).transform_pivot("sector", value="value", groupby=["date"]).add_params(hover)
    pts = lines.mark_point(filled=True, size=40).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    lockdown = alt.Chart(pd.DataFrame({"date": [pd.Timestamp("2020-03-15")]})).mark_rule(
        strokeDash=[4, 4], color="#444").encode(x="date:T")
    st.altair_chart((lines + pts + rule + lockdown).properties(height=380), width="stretch")
    st.caption("Dashed line: mid-March 2020, when lockdowns began. Data ends December 2021 "
               "(the Yelp snapshot stops partway through January 2022).")

# ------------------------------------------------------------------ chart 2: peak 2019 vs peak 2021
st.subheader("Busiest month of 2019 vs. busiest month of 2021")
st.markdown(
    "For each group we take its single busiest month in 2019 and in 2021. The gap shows "
    "how far even the *best* month of 2021 fell short of pre-pandemic highs."
)

c1, c2 = st.columns([1, 3])
by = c1.radio("Compare by", ["Sector", "Location"])
if by == "Sector":
    metros = sorted(m.metro.unique())
    limit = c2.multiselect("Limit to locations", metros, default=metros)
    sub, key = m[m.metro.isin(limit)], "sector"
else:
    limit = c2.multiselect("Limit to sectors", SECTORS, default=SECTORS)
    sub, key = m[m.sector.isin(limit)], "metro"

g = sub.groupby([key, "month"], as_index=False).reviews.sum()
g["year"] = g.month.str[:4]
peaks = (g[g.year.isin(["2019", "2021"])].groupby([key, "year"]).reviews.max()
         .unstack().dropna().rename(columns={"2019": "peak_2019", "2021": "peak_2021"}))
peaks["change"] = peaks.peak_2021 / peaks.peak_2019 - 1
peaks["label_x"] = peaks[["peak_2019", "peak_2021"]].max(axis=1)
peaks = peaks.reset_index().sort_values("change")
order = peaks[key].tolist()
label = "Sector" if key == "sector" else "Location"

if peaks.empty:
    st.info("Pick at least one option above.")
else:
    long = peaks.melt(id_vars=[key, "change"], value_vars=["peak_2019", "peak_2021"],
                      var_name="which", value_name="reviews")
    long["which"] = long.which.map({"peak_2019": "Peak month 2019", "peak_2021": "Peak month 2021"})
    y = alt.Y(f"{key}:N", sort=order, title=None, axis=alt.Axis(labelLimit=260, labelFontSize=12))
    tip = [alt.Tooltip(f"{key}:N", title=label), alt.Tooltip("peak_2019:Q", title="Peak 2019", format=","),
           alt.Tooltip("peak_2021:Q", title="Peak 2021", format=","),
           alt.Tooltip("change:Q", title="Change", format="+.0%")]
    link = alt.Chart(peaks).mark_rule(color="#bbb", strokeWidth=2).encode(
        y=y, x=alt.X("peak_2019:Q", title="Reviews in the peak month"), x2="peak_2021:Q", tooltip=tip)
    dots = alt.Chart(long).mark_circle(size=110, opacity=1).encode(
        y=y, x="reviews:Q",
        color=alt.Color("which:N", title=None, scale=alt.Scale(range=["#9e9e9e", "#1f77b4"]),
                        legend=alt.Legend(orient="top")),
        tooltip=[alt.Tooltip(f"{key}:N", title=label), alt.Tooltip("which:N", title=" "),
                 alt.Tooltip("reviews:Q", title="Reviews", format=",")],
    )
    text = alt.Chart(peaks).mark_text(align="left", dx=8, fontSize=12, color="#333").encode(
        y=y, x=alt.X("label_x:Q"), text=alt.Text("change:Q", format="+.0%"))
    st.altair_chart((link + dots + text).properties(height=max(220, 34 * len(peaks))),
                    width="stretch")
    st.caption("Grey = busiest month of 2019, blue = busiest month of 2021; the label is the "
               "% change. Sorted from biggest drop to smallest.")
