"""Page 2: How long are reviews at each star rating? (data built by prep_reviews.py)"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

DATA = Path(__file__).parent.parent / "dataset"
RED = "#d62728"


@st.cache_data
def load_reviews():
    return pd.read_csv(DATA / "processed" / "review_sample.csv")


FEATURE_LABELS = {
    "words": "Review length (word count)",
    "metro": "Location (metro area)",
    "year": "Review year",
    "is_restaurant": "Restaurant status",
    "useful": "Useful votes",
    "funny": "Funny votes",
    "cool": "Cool votes",
}


@st.cache_data(show_spinner="Measuring feature importance…", max_entries=16)
def rating_importance(features, high_rating):
    features = features.loc[:, features.nunique() > 1].copy()
    features = features.astype({"metro": "category"} if "metro" in features else {})
    train_x, test_x, train_y, test_y = train_test_split(
        features, high_rating, test_size=0.25, stratify=high_rating, random_state=839
    )
    model = HistGradientBoostingClassifier(
        categorical_features="from_dtype", max_iter=100, random_state=839
    ).fit(train_x, train_y)
    auc = roc_auc_score(test_y, model.predict_proba(test_x)[:, 1])
    importance = permutation_importance(
        model, test_x, test_y, scoring="roc_auc", n_repeats=5, random_state=839
    )
    scores = pd.DataFrame({
        "feature": [FEATURE_LABELS[column] for column in features],
        "importance": importance.importances_mean,
    }).sort_values("importance", ascending=False)
    return scores, auc, len(test_y)


reviews = load_reviews()

st.title("What's in a review?")
st.markdown(
    "Do people write more when they're unhappy? Each box shows how long reviews are "
    "at one star rating, using a random sample of Yelp reviews."
)

# ---------------------------------------------------------------- filters (one row)
f1, f2, f3 = st.columns([1, 1, 2])
metro_choice = f1.selectbox("Metro area", ["All metros"] + sorted(reviews.metro.unique()))
scope = f2.radio("Businesses", ["All businesses", "Restaurants only"], horizontal=True)
year_min, year_max = int(reviews.year.min()), int(reviews.year.max())
years = f3.slider("Review year", year_min, year_max, (year_min, year_max))

df = reviews[reviews.year.between(*years)]
if metro_choice != "All metros":
    df = df[df.metro == metro_choice]
if scope == "Restaurants only":
    df = df[df.is_restaurant]

if df.empty:
    st.info("No reviews match these filters.")
    st.stop()

# ---------------------------------------------------------------- headline numbers
med = df.groupby("stars").words.median()
c1, c2, c3 = st.columns(3)
c1.metric("Reviews in view", f"{len(df):,}")
c2.metric("Median length, 1-star", f"{med.get(1, float('nan')):.0f} words")
c3.metric("Median length, 5-star", f"{med.get(5, float('nan')):.0f} words")

# ---------------------------------------------------------------- box plot
st.subheader("Review length by star rating")

# Pre-compute box-plot stats so the chart stays fast with 100k+ reviews.
stats = (
    df.groupby("stars").words
    .describe(percentiles=[0.25, 0.5, 0.75])
    .rename(columns={"25%": "q1", "50%": "median", "75%": "q3"})
    .reset_index()
)
iqr = stats.q3 - stats.q1
# Whiskers: furthest data point within 1.5 x IQR of the box (Tukey).
stats["lo"] = [
    df.loc[(df.stars == s) & (df.words >= q1 - 1.5 * i), "words"].min()
    for s, q1, i in zip(stats.stars, stats.q1, iqr)
]
stats["hi"] = [
    df.loc[(df.stars == s) & (df.words <= q3 + 1.5 * i), "words"].max()
    for s, q3, i in zip(stats.stars, stats.q3, iqr)
]
stats["label"] = stats.stars.map(lambda s: "★" * s)

x = alt.X("label:N", title="Star rating", sort=[("★" * s) for s in range(1, 6)],
          axis=alt.Axis(labelAngle=0, labelFontSize=14))
tooltip = [
    alt.Tooltip("label:N", title="Rating"),
    alt.Tooltip("count:Q", title="Reviews", format=","),
    alt.Tooltip("median:Q", title="Median words", format=",.0f"),
    alt.Tooltip("q1:Q", title="25th percentile", format=",.0f"),
    alt.Tooltip("q3:Q", title="75th percentile", format=",.0f"),
    alt.Tooltip("mean:Q", title="Mean words", format=",.0f"),
]
base = alt.Chart(stats).encode(x=x, tooltip=tooltip)
whisker = base.mark_rule(color="#555", strokeWidth=1.5).encode(
    y=alt.Y("lo:Q", title="Words in review"), y2="hi:Q"
)
caps = alt.layer(
    base.mark_tick(color="#555", size=24, thickness=1.5).encode(y="lo:Q"),
    base.mark_tick(color="#555", size=24, thickness=1.5).encode(y="hi:Q"),
)
box = base.mark_bar(size=56, color=RED, opacity=0.35, stroke=RED, strokeWidth=1.5,
                    cornerRadius=3).encode(y="q1:Q", y2="q3:Q")
median = base.mark_tick(color="#111", size=56, thickness=2.5).encode(y="median:Q")
labels = base.mark_text(dx=34, align="left", fontSize=12, color="#333").encode(
    y="median:Q", text=alt.Text("median:Q", format=",.0f")
)

chart = alt.layer(whisker, caps, box, median, labels).properties(height=440)
st.altair_chart(chart, use_container_width=True)
st.caption(
    "Box = middle 50% of reviews; dark line = median (number beside it); whiskers reach "
    "the longest and shortest reviews within 1.5× the box height. Very long outliers are hidden."
)

# ---------------------------------------------------------------- annual trends
st.subheader("Average review length and rating over time")
yearly = (
    df.groupby("year")
    .agg(
        reviews=("stars", "size"),
        average_words=("words", "mean"),
        average_stars=("stars", "mean"),
    )
    .reset_index()
)
year_axis = alt.X(
    "year:Q",
    title="Review year",
    axis=alt.Axis(format="d", tickMinStep=1),
)
year_tooltip = [
    alt.Tooltip("year:Q", title="Year", format="d"),
    alt.Tooltip("reviews:Q", title="Reviews in sample", format=","),
]
length_trend = alt.Chart(yearly).mark_line(point=True, color=RED).encode(
    x=year_axis,
    y=alt.Y("average_words:Q", title="Average words per review"),
    tooltip=year_tooltip + [
        alt.Tooltip("average_words:Q", title="Average words", format=".1f"),
    ],
).properties(height=210)
rating_trend = alt.Chart(yearly).mark_line(point=True, color="#1f77b4").encode(
    x=year_axis,
    y=alt.Y("average_stars:Q", title="Average rating (stars)", scale=alt.Scale(domain=[1, 5])),
    tooltip=year_tooltip + [
        alt.Tooltip("average_stars:Q", title="Average rating", format=".2f"),
    ],
).properties(height=210)
trend_chart = alt.vconcat(length_trend, rating_trend, spacing=8).resolve_scale(
    x="shared", y="independent"
)
st.altair_chart(trend_chart, use_container_width=True)
st.caption(
    "Each point is the annual average for reviews matching the filters. Hover to see the "
    "sample count; years with fewer sampled reviews are less stable."
)

# ---------------------------------------------------------------- context bar chart
st.subheader("How many reviews get each rating?")
share = df.stars.value_counts(normalize=True).rename("share").reset_index()
share["label"] = share.stars.map(lambda s: "★" * s)
bars = alt.Chart(share).mark_bar(color=RED, opacity=0.8, cornerRadiusEnd=3, size=28).encode(
    y=alt.Y("label:N", title=None, sort=[("★" * s) for s in range(5, 0, -1)],
            axis=alt.Axis(labelFontSize=14)),
    x=alt.X("share:Q", title="Share of reviews", axis=alt.Axis(format="%", tickCount=5)),
    tooltip=[alt.Tooltip("label:N", title="Rating"),
             alt.Tooltip("share:Q", title="Share", format=".1%")],
)
bar_labels = bars.mark_text(align="left", dx=4, fontSize=12, color="#333").encode(
    text=alt.Text("share:Q", format=".0%")
)
st.altair_chart((bars + bar_labels).properties(height=220), use_container_width=True)

st.caption(
    f"Source: Yelp Open Dataset — a random sample of {len(reviews):,} of its ~7 million "
    f"reviews ({year_min}–{year_max}), built by prep_reviews.py."
)

st.subheader("What predicts a higher rating?")
st.markdown(
    "The model predicts whether a review gets **4–5 stars** or **1–3 stars** "
    "using the reviews that match the filters above."
)
st.caption(
    "Yelp links photos to businesses. The data can’t tell us whether an individual review "
    "included a photo or what its color or brightness was."
)
include_votes = st.checkbox("Include votes added after the review was posted")
columns = list(FEATURE_LABELS) if include_votes else ["words", "metro", "year", "is_restaurant"]
features = df[columns]
high_rating = df.stars.ge(4)
if len(df) < 100 or high_rating.value_counts().reindex([True, False], fill_value=0).min() < 20:
    st.info("Choose broader filters to include at least 100 reviews and 20 in each rating group.")
elif not features.nunique().gt(1).any():
    st.info("Choose broader filters to compare features that vary across reviews.")
else:
    scores, auc, test_size = rating_importance(features, high_rating)
    importance_chart = alt.Chart(scores).mark_bar(color=RED, cornerRadiusEnd=3, size=24).encode(
        y=alt.Y("feature:N", title=None, sort=scores.feature.tolist()),
        x=alt.X("importance:Q", title="Drop in test AUC when the feature is shuffled",
                axis=alt.Axis(format=".3f")),
        tooltip=[
            alt.Tooltip("feature:N", title="Feature"),
            alt.Tooltip("importance:Q", title="Mean drop in AUC", format=".4f"),
        ],
    ).properties(height=alt.Step(38))
    st.altair_chart(importance_chart, use_container_width=True)
    st.caption(
        f"Test AUC was {auc:.3f} on {test_size:,} held-out reviews (0.5 is chance). Each bar "
        "shows the average drop in AUC across five shuffles. A drop near zero means the "
        "model got little predictive value from that feature. Features fixed by the filters "
        "are omitted. The bars measure predictive value, without showing whether a feature "
        "is associated with higher or lower ratings."
    )
