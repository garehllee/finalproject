"""Page 1: how review activity collapsed and recovered, by business sector."""
import altair as alt
import pandas as pd
import streamlit as st

from story_common import FOOD, SECTOR_COLORS, SECTORS, monthly

m = monthly()
color = alt.Scale(domain=SECTORS, range=SECTOR_COLORS)

st.title("How the pandemic affected local businesses, as seen through Yelp reviews.")
st.markdown(
    "We used the Yelp Open Dataset, which contains nearly 7 million reviews and more than "
    "150,000 businesses. Our analysis covers 10 U.S. metro areas. We used review activity as "
    "a proxy for business visits. As people went out less during the pandemic, review counts "
    "fell. We compare that decline across business types and places, then forecast how many "
    "reviews we might have seen without the pandemic."
)

# ------------------------------------------------------------------ chart 1: reviews over time
st.header("Reviews per month, before and during the pandemic")

st.markdown("**Choose business types to show**")
st.html("""
<style>
.st-key-business_type_filters [data-testid="stColumn"] [data-testid="stVerticalBlock"] {
    row-gap: 0.25rem;
}
</style>
""")
with st.container(key="business_type_filters"):
    cols = [column.container(gap=None) for column in st.columns(4)]
    picked = [s for i, s in enumerate(SECTORS)
              if cols[i % 4].checkbox(s, value=s in FOOD + ["Beauty & spas"], key=f"p1_{s}")]

months = sorted(m.month.unique())
fmt_month = lambda s: pd.Timestamp(s + "-01").strftime("%b %Y")
c1, c2 = st.columns([3, 2])
start, end = c1.select_slider("Time range", options=months, value=("2018-01", months[-1]),
                              format_func=fmt_month)
scale = c2.radio("Show as", ["% of normal (2019 = 100%)", "Number of reviews"],
                 help="'% of normal' puts small and large business types on the same scale: "
                      "100% means as many reviews as an average 2019 month.")
indexed = scale.startswith("%")

if not picked:
    st.info("Tick at least one business type above.")
else:
    t = m[m.sector.isin(picked)].groupby(["date", "month", "sector"], as_index=False).reviews.sum()
    base19 = t[t.month.str.startswith("2019")].groupby("sector").reviews.mean()
    t["pct"] = t.reviews / t.sector.map(base19)

    # takeaway computed from the data, so it stays true for any selection
    apr = t[t.month == "2020-04"].set_index("sector").pct
    dec = t[t.month == "2021-12"].set_index("sector").pct
    if len(apr) and len(dec):
        april = f"{apr.min():.0%}" if len(apr) == 1 else f"{apr.min():.0%}–{apr.max():.0%}"
        december = f"{dec.min():.0%}" if len(dec) == 1 else f"{dec.min():.0%}–{dec.max():.0%}"
        st.markdown(
            f"**In April 2020, reviews fell to {april} of pre-pandemic levels. "
            f"By December 2021, they had recovered to {december} of the 2019 monthly average.**"
        )
        if len(dec) > 1 and dec.max() > dec.min():
            st.markdown(
                f"{dec.idxmax()} recovered the most by December 2021 and "
                f"{dec.idxmin()} the least, relative to their 2019 monthly averages."
            )

    t = t[(t.month >= start) & (t.month <= end)]
    t["value"] = t.pct if indexed else t.reviews
    yfield = alt.Y("value:Q", title="Reviews, % of 2019 average" if indexed else "Reviews per month",
                   axis=alt.Axis(format="%" if indexed else ",.0f"))

    hover = alt.selection_point(fields=["date"], nearest=True, on="pointerover", empty=False)
    base = alt.Chart(t).encode(x=alt.X("date:T", title=None, axis=alt.Axis(format="%b %Y")))
    lines = base.mark_line(strokeWidth=2).encode(
        y=yfield,
        color=alt.Color("sector:N", scale=color, title="Business type", sort=SECTORS,
                        legend=alt.Legend(values=picked, labelLimit=300)),
    )
    pts = lines.mark_point(filled=True, size=40).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    rule = base.mark_rule(color="#888").encode(
        opacity=alt.condition(hover, alt.value(0.6), alt.value(0)),
        tooltip=[alt.Tooltip("date:T", title="Month", format="%B %Y")]
        + [alt.Tooltip(f"{s}:Q", title=s, format=".0%" if indexed else ",.0f") for s in picked],
    ).transform_pivot("sector", value="value", groupby=["date"]).add_params(hover)

    layers = [lines, pts, rule]
    if start <= "2020-03" <= end:
        ld = pd.DataFrame({"date": [pd.Timestamp("2020-03-15")], "label": ["Lockdowns begin"]})
        layers += [alt.Chart(ld).mark_rule(strokeDash=[4, 4], color="#444").encode(x="date:T"),
                   alt.Chart(ld).mark_text(align="left", dx=4, y=8, color="#444", fontSize=12)
                   .encode(x="date:T", text="label:N")]
    if indexed:
        layers.append(alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(color="#999", strokeDash=[2, 2])
                      .encode(y="y:Q"))
    st.altair_chart(alt.layer(*layers).properties(height=400), use_container_width=True)
    st.markdown(
        "Each line is one type of business. Hover to see every line's value "
        "for that month." + (" The dotted line at 100% is a normal 2019 month; below it means fewer "
                              "reviews than normal." if indexed else "")
        + " Data ends December 2021 because the Yelp snapshot stops partway through January 2022."
    )

# ------------------------------------------------------------------ chart 2: peak 2019 vs peak 2021
st.header("Businesses struggled to recover from pre-pandemic highs")
st.markdown(
    "We compare the busiest month in 2019 with the busiest month in 2021. "
    "The dots overlap when both peak months had the same number of reviews. "
    "Use the filters to see which business types or cities came closest to their 2019 peaks."
)

c1, c2 = st.columns([1, 3])
by = c1.radio("Compare", ["Business types", "Cities"])
if by == "Business types":
    metros = sorted(m.metro.unique())
    limit = c2.multiselect("Include these cities", metros, default=metros)
    sub, key = m[m.metro.isin(limit)], "sector"
else:
    limit = c2.multiselect("Include these business types", SECTORS, default=SECTORS)
    sub, key = m[m.sector.isin(limit)], "metro"

g = sub.groupby([key, "month"], as_index=False).reviews.sum()
g["year"] = g.month.str[:4]
peaks = (g[g.year.isin(["2019", "2021"])].groupby([key, "year"]).reviews.max()
         .unstack().reindex(columns=["2019", "2021"]).dropna().rename(columns={"2019": "peak_2019", "2021": "peak_2021"}))
peaks["change"] = peaks.peak_2021 / peaks.peak_2019 - 1
peaks["label_x"] = peaks[["peak_2019", "peak_2021"]].max(axis=1)
peaks = peaks.reset_index().sort_values("change")
order = peaks[key].tolist()
label = "Business type" if key == "sector" else "City"

if peaks.empty:
    st.info("Pick at least one option above.")
else:
    worst, best = peaks.iloc[0], peaks.iloc[-1]
    st.markdown(
        f"**Biggest drop: {worst[key]} ({worst.change:+.0%}). Smallest: {best[key]} ({best.change:+.0%}).**"
    )
    long = peaks.melt(id_vars=[key, "change"], value_vars=["peak_2019", "peak_2021"],
                      var_name="which", value_name="reviews")
    long["which"] = long.which.map({"peak_2019": "Busiest month of 2019", "peak_2021": "Busiest month of 2021"})
    dot_colors = {
        "Busiest month of 2019": "#9E9E9E",
        "2021 decrease": "#F02032",
        "2021 increase": "#247A49",
        "2021 no change": "#575757",
    }
    long["dot"] = long["which"]
    is_2021 = long.which == "Busiest month of 2021"
    long.loc[is_2021 & long.change.lt(0), "dot"] = "2021 decrease"
    long.loc[is_2021 & long.change.gt(0), "dot"] = "2021 increase"
    long.loc[is_2021 & long.change.eq(0), "dot"] = "2021 no change"
    y = alt.Y(f"{key}:N", sort=order, title=None, axis=alt.Axis(labelLimit=260, labelFontSize=12))
    tip = [alt.Tooltip(f"{key}:N", title=label),
           alt.Tooltip("peak_2019:Q", title="Busiest month 2019 (reviews)", format=","),
           alt.Tooltip("peak_2021:Q", title="Busiest month 2021 (reviews)", format=","),
           alt.Tooltip("change:Q", title="Change", format="+.0%")]
    link = alt.Chart(peaks).mark_rule(color="#bbb", strokeWidth=2).encode(
        y=y, x=alt.X("peak_2019:Q", title="Reviews in the busiest month"), x2="peak_2021:Q", tooltip=tip)
    dots = alt.Chart(long).mark_circle(size=110, opacity=1).encode(
        y=y, x="reviews:Q",
        color=alt.Color("dot:N", title=None,
                        scale=alt.Scale(domain=list(dot_colors), range=list(dot_colors.values())),
                        legend=alt.Legend(orient="top", labelLimit=300)),
        tooltip=tip[:1] + [alt.Tooltip("which:N", title=" "),
                           alt.Tooltip("reviews:Q", title="Reviews", format=",")],
    )
    text = alt.Chart(peaks).mark_text(align="left", dx=8, fontSize=12, color="#333").encode(
        y=y, x=alt.X("label_x:Q"), text=alt.Text("change:Q", format="+.0%"))
    st.altair_chart((link + dots + text).properties(height=max(220, 34 * len(peaks))),
                    use_container_width=True)
    st.markdown(
        "Light gray dots mark the busiest month of 2019. The 2021 dot is red for a decrease, "
        "green for an increase, and dark gray for no change. "
        "The number is the % change between them. Rows are sorted from the biggest drop (top) to "
        "the smallest. The x-axis is the raw number of reviews, so large groups sit further right."
    )
