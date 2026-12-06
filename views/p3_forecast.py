"""Page 3: a scikit-learn forecast of what reviews 'should' have been, vs. what happened."""
import altair as alt
import pandas as pd
import streamlit as st

from story_common import SECTORS, forecast, monthly

res, metrics, n_series = forecast()
m = monthly()

st.title("What should have happened")
st.markdown(
    "We trained a machine-learning model on 2014–2019 Yelp activity to learn each city's and "
    "sector's normal pattern: its seasonality, its size and its growth trend. Then we asked it "
    "to predict 2020 and 2021 **as if the pandemic never happened**. The gap between the "
    "prediction and reality is the pandemic's shortfall."
)

c1, c2 = st.columns(2)
metros = sorted(res.metro.unique())
pick_m = c1.multiselect("Locations", metros, default=metros)
pick_s = c2.multiselect("Sectors", [s for s in SECTORS if s in set(res.sector)],
                        default=[s for s in SECTORS if s in set(res.sector)])

sel = res[res.metro.isin(pick_m) & res.sector.isin(pick_s)]
if sel.empty:
    st.info("Pick at least one location and one sector.")
    st.stop()

# ------------------------------------------------------------------ headline numbers
fc = sel[sel.kind == "forecast"]
pred, act = fc.predicted.sum(), fc.actual.sum()
k1, k2, k3 = st.columns(3)
k1.metric("Predicted reviews, 2020–21", f"{pred:,.0f}")
k2.metric("Actual reviews, 2020–21", f"{act:,.0f}")
k3.metric("Shortfall", f"{1 - act / pred:.0%}", f"{act - pred:,.0f} reviews", delta_color="normal")

# ------------------------------------------------------------------ chart 1: predicted vs actual
st.subheader("Predicted vs. actual reviews per month")
hist = (m[m.metro.isin(pick_m) & m.sector.isin(pick_s) & (m.month >= "2018-01") & (m.month < "2020-01")]
        .groupby("date", as_index=False).reviews.sum().rename(columns={"reviews": "actual"}))
fct = sel.groupby(["date", "kind"], as_index=False)[["predicted", "actual"]].sum()
act_line = pd.concat([hist, fct[fct.kind == "forecast"][["date", "actual"]]]).sort_values("date")

base_x = alt.X("date:T", title=None, axis=alt.Axis(format="%b %Y"))
gap = alt.Chart(fct[fct.kind == "forecast"]).mark_area(color="#d62728", opacity=0.15).encode(
    x=base_x, y=alt.Y("predicted:Q", title="Reviews per month"), y2="actual:Q")
a = alt.Chart(act_line.assign(series="Actual")).mark_line(strokeWidth=2.5).encode(
    x=base_x, y="actual:Q", color=alt.Color("series:N", title=None))
p = alt.Chart(fct.assign(series=fct.kind.map({"forecast": "Model prediction (no pandemic)",
                                              "backtest": "Model check: 2019 predicted from 2018"})
                         )).mark_line(strokeWidth=2, strokeDash=[6, 4]).encode(
    x=base_x, y="predicted:Q", detail="kind:N",
    color=alt.Color("series:N", title=None, scale=alt.Scale(
        domain=["Actual", "Model prediction (no pandemic)", "Model check: 2019 predicted from 2018"],
        range=["#1f77b4", "#d62728", "#aaaaaa"]), legend=alt.Legend(orient="top", labelLimit=400)))
tip = alt.Chart(fct).mark_circle(size=60, opacity=0).encode(
    x=base_x, y="predicted:Q",
    tooltip=[alt.Tooltip("date:T", title="Month", format="%B %Y"),
             alt.Tooltip("predicted:Q", title="Predicted", format=",.0f"),
             alt.Tooltip("actual:Q", title="Actual", format=",.0f")])
st.altair_chart((gap + a + p + tip).properties(height=360), width="stretch")
st.caption("Red shading = reviews the model expected that never came. The grey dashed line in "
           "2019 is a test: the same method predicting 2019 using only data up to 2018. It shows "
           "how close the model gets in a normal year.")

# ------------------------------------------------------------------ chart 2: shortfall comparison
st.subheader("Where was the shortfall biggest?")
by = st.radio("Compare", ["Sector", "Location"], horizontal=True, key="p3_by")
key = "sector" if by == "Sector" else "metro"
s = fc.groupby(key)[["predicted", "actual"]].sum()
s["shortfall"] = 1 - s.actual / s.predicted
s = s.reset_index().sort_values("shortfall", ascending=False)
bars = alt.Chart(s).mark_bar(color="#d62728", cornerRadiusEnd=4, height=18).encode(
    y=alt.Y(f"{key}:N", sort=s[key].tolist(), title=None, axis=alt.Axis(labelLimit=260, labelFontSize=12)),
    x=alt.X("shortfall:Q", title="Shortfall vs. prediction, 2020–21", axis=alt.Axis(format="%", tickCount=6)),
    tooltip=[alt.Tooltip(f"{key}:N", title=by), alt.Tooltip("predicted:Q", title="Predicted", format=",.0f"),
             alt.Tooltip("actual:Q", title="Actual", format=",.0f"),
             alt.Tooltip("shortfall:Q", title="Shortfall", format=".0%")])
labels = bars.mark_text(align="left", dx=4, color="#333").encode(text=alt.Text("shortfall:Q", format=".0%"))
st.altair_chart((bars + labels).properties(height=max(200, 28 * len(s))), width="stretch")

# ------------------------------------------------------------------ model card
with st.expander("How the model works, and how good it is"):
    st.markdown(
        f"""
- **Model**: scikit-learn `HistGradientBoostingRegressor` (gradient-boosted trees), one model
  across all {n_series} city × sector series that had at least 100 reviews in 2018–19.
- **Predicts**: the log of reviews in a given month for one city and sector.
- **Inputs**: reviews in the same month 1, 2 and 3 years earlier; the previous year's growth;
  month of the year; city; sector. For 2020 the newest input is 2019; for 2021 a separate model
  skips a year, so it also only sees 2019 or earlier. No pandemic-era data is ever used.
- **Training data**: target years 2014–2019.
"""
    )
    st.table(pd.DataFrame(metrics).T.style.format("{:.3f}"))
    st.markdown(
        "*Reading the check*: \"median error per series-month\" is the typical % miss for one city "
        "and sector in one month; \"total predicted / actual\" above 1 means the model slightly "
        "over-predicts overall. Because it over-predicts a little in a normal year, read the "
        "shortfall as an upper-end estimate (maybe 4–7 points too high). Reviews are a proxy for "
        "customer activity, not revenue."
    )
