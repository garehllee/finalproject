"""Page 3: a scikit-learn forecast of what reviews 'should' have been, vs. what happened."""
import altair as alt
import pandas as pd
import streamlit as st

from story_common import SECTORS, forecast, monthly

res, metrics, n_series = forecast()
m = monthly()

st.title("What should have happened")
st.markdown(
    "How many reviews were *lost* to the pandemic? To answer that we need to know what 2020 and "
    "2021 would have looked like without it. We trained a **machine-learning model** on "
    "2014–2019 Yelp data. It learned each city's and business type's normal size, seasonal "
    "ups and downs, and growth. Then it predicted 2020–2021 **as if the pandemic never happened**. "
    "The gap between that prediction and what really happened is the pandemic's toll."
)

c1, c2 = st.columns(2)
metros = sorted(res.metro.unique())
sectors = [s for s in SECTORS if s in set(res.sector)]
pick_m = c1.multiselect("Cities", metros, default=metros)
pick_s = c2.multiselect("Types of business", sectors, default=sectors)

sel = res[res.metro.isin(pick_m) & res.sector.isin(pick_s)]
if sel.empty:
    st.info("Pick at least one city and one type of business.")
    st.stop()

# ------------------------------------------------------------------ headline numbers
fc = sel[sel.kind == "forecast"]
pred, act = fc.predicted.sum(), fc.actual.sum()
short = 1 - act / pred
st.markdown(f"#### The model expected {pred:,.0f} reviews in 2020–21. There were {act:,.0f}: "
            f"**{short:.0%} fewer**.")
k1, k2, k3 = st.columns(3)
k1.metric("Expected without the pandemic", f"{pred:,.0f}", help="Model prediction, 2020–2021 total")
k2.metric("What actually happened", f"{act:,.0f}", help="Actual Yelp reviews, 2020–2021 total")
k3.metric(f"Missing reviews ({short:.0%} of expected)", f"{pred - act:,.0f}",
          help="Expected minus actual, 2020–2021 total")

# ------------------------------------------------------------------ chart 1: predicted vs actual
st.header("1. Expected vs. actual reviews, month by month")
hist = (m[m.metro.isin(pick_m) & m.sector.isin(pick_s) & (m.month >= "2018-01") & (m.month < "2020-01")]
        .groupby("date", as_index=False).reviews.sum().rename(columns={"reviews": "actual"}))
fct = sel.groupby(["date", "kind"], as_index=False)[["predicted", "actual"]].sum()
act_line = pd.concat([hist, fct[fct.kind == "forecast"][["date", "actual"]]]).sort_values("date")

ACT, PRED, TEST = "Actual reviews", "Expected without pandemic", "Model test: 2019, predicted from 2018 data"
base_x = alt.X("date:T", title=None, axis=alt.Axis(format="%b %Y"))
legend = alt.Color("series:N", title=None, scale=alt.Scale(domain=[ACT, PRED, TEST],
                                                           range=["#1f77b4", "#d62728", "#aaaaaa"]),
                   legend=alt.Legend(orient="top", labelLimit=400))
gap = alt.Chart(fct[fct.kind == "forecast"]).mark_area(color="#d62728", opacity=0.15).encode(
    x=base_x, y=alt.Y("predicted:Q", title="Reviews per month", axis=alt.Axis(format=",.0f")),
    y2="actual:Q")
a = alt.Chart(act_line.assign(series=ACT)).mark_line(strokeWidth=2.5).encode(
    x=base_x, y="actual:Q", color=legend)
p = alt.Chart(fct.assign(series=fct.kind.map({"forecast": PRED, "backtest": TEST}))).mark_line(
    strokeWidth=2, strokeDash=[6, 4]).encode(x=base_x, y="predicted:Q", detail="kind:N", color=legend)
tip = alt.Chart(fct).mark_circle(size=60, opacity=0).encode(
    x=base_x, y="predicted:Q",
    tooltip=[alt.Tooltip("date:T", title="Month", format="%B %Y"),
             alt.Tooltip("predicted:Q", title="Expected", format=",.0f"),
             alt.Tooltip("actual:Q", title="Actual", format=",.0f")])
st.altair_chart((gap + a + p + tip).properties(height=380), width="stretch")
st.caption(
    "**How to read this:** blue = real reviews. Red dashed = what the model expected if the pandemic "
    "had not happened. **The red shaded gap is the missing reviews.** The grey dashed line in 2019 "
    "is a test: the same model predicting 2019 using only data up to 2018. It shows how close the "
    "model gets in a normal year."
)

# ------------------------------------------------------------------ chart 2: shortfall comparison
st.header("2. Who lost the most?")
by = st.radio("Compare", ["Types of business", "Cities"], horizontal=True, key="p3_by")
key = "sector" if by == "Types of business" else "metro"
s = fc.groupby(key)[["predicted", "actual"]].sum()
s["shortfall"] = 1 - s.actual / s.predicted
s = s.reset_index().sort_values("shortfall", ascending=False)
st.markdown(f"**{s.iloc[0][key]}** lost the most ({s.iloc[0].shortfall:.0%} of expected reviews); "
            f"**{s.iloc[-1][key]}** lost the least ({s.iloc[-1].shortfall:.0%}).")
bars = alt.Chart(s).mark_bar(color="#d62728", cornerRadiusEnd=4, height=18).encode(
    y=alt.Y(f"{key}:N", sort=s[key].tolist(), title=None, axis=alt.Axis(labelLimit=260, labelFontSize=12)),
    x=alt.X("shortfall:Q", title="Share of expected 2020–21 reviews that never happened",
            axis=alt.Axis(format="%", tickCount=6)),
    tooltip=[alt.Tooltip(f"{key}:N", title=by), alt.Tooltip("predicted:Q", title="Expected", format=",.0f"),
             alt.Tooltip("actual:Q", title="Actual", format=",.0f"),
             alt.Tooltip("shortfall:Q", title="Missing", format=".0%")])
labels = bars.mark_text(align="left", dx=4, color="#333").encode(text=alt.Text("shortfall:Q", format=".0%"))
st.altair_chart((bars + labels).properties(height=max(200, 28 * len(s))), width="stretch")
st.caption("A bar of 40% means 4 in 10 of the reviews the model expected in 2020–21 never came.")

# ------------------------------------------------------------------ model card
with st.expander("How the model works, and how much to trust it"):
    one = metrics["1-year-ahead backtest (2019)"]
    two = metrics["2-year-ahead backtest (2019)"]
    st.markdown(
        f"""
**In plain terms:** the model looks at a city's reviews for a type of business in the same month
over the previous few years, plus how fast that group was growing. From that it predicts the
next year. It never sees any data from 2020 or later.

**How accurate is it?** We tested it on a normal year by pretending it was the end of 2018 and
predicting 2019:
- Predicting **one year ahead** (like 2020), a typical city-and-business-type month was off by
  about **{one['median error per series-month']:.0%}**. Across everything it predicted
  **{one['total predicted / actual'] - 1:+.0%}** too many reviews in total.
- Predicting **two years ahead** (like 2021), the typical miss was about
  **{two['median error per series-month']:.0%}**, and **{two['total predicted / actual'] - 1:+.0%}** in total.

Because the model runs a little high even in a normal year, the true shortfall is probably a few
points smaller than shown. It is still far bigger than the model's normal error.

**Technical details** (for the course requirement):
- scikit-learn `HistGradientBoostingRegressor` (gradient-boosted decision trees), trained on
  {n_series} city × business-type series that had at least 100 reviews in 2018–19.
- Predicts the log of monthly reviews.
- Inputs: reviews in the same month 1, 2 and 3 years earlier; the previous year's growth;
  month of year; city; business type.
- Training targets cover 2014–2019. 2021 is predicted by a second model that skips a year, so it
  also uses only 2019-or-earlier inputs.
- R² on the log scale in the 2019 test: {one['R² (log scale)']:.2f} (1 year ahead),
  {two['R² (log scale)']:.2f} (2 years ahead).
- Reviews stand in for customer activity. They don't measure revenue.
"""
    )
