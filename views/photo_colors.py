"""Page 3: Does the color of a business's photos go with its rating?
(data built by prep_photos.py from the photo parts in dataset/photos/)"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent.parent / "dataset" / "processed"

COLOR_ORDER = ["Red", "Orange", "Yellow", "Green", "Cyan", "Blue", "Purple / pink", "Neutral"]
# Box fills: the color itself, softened so the median line and whiskers stay readable.
COLOR_FILL = {
    "Red": "#e0453a", "Orange": "#f08c2e", "Yellow": "#f2cc3d", "Green": "#4caf50",
    "Cyan": "#33b8c4", "Blue": "#3f74d6", "Purple / pink": "#a65bc9", "Neutral": "#b5b5b5",
}
BRIGHT_ORDER = ["Darkest", "Dark", "Medium", "Bright", "Brightest"]
BRIGHT_FILL = {"Darkest": "#3a3a3a", "Dark": "#6b6b6b", "Medium": "#999999",
               "Bright": "#c8c8c8", "Brightest": "#ececec"}
LABELS = {"All photos": None, "Food": "food", "Inside": "inside", "Outside": "outside",
          "Drink": "drink", "Menu": "menu"}


@st.cache_data
def load_photos():
    df = pd.read_csv(DATA / "photo_colors.csv")
    # brightness fifths over ALL photos, so the bins don't shift when you filter
    df["bright_group"] = pd.qcut(df.brightness, 5, labels=BRIGHT_ORDER).astype(str)
    return df


photos = load_photos()

st.title("Does photo color go with the rating?")
st.markdown(
    "Each Yelp photo is sorted by its **dominant color** (or as *neutral* if it's mostly "
    "grey, white or black). Each box shows the average star ratings of the businesses "
    "behind those photos."
)

# ---------------------------------------------------------------- filters (one row)
f1, f2, f3 = st.columns([1.3, 1, 1])
group_by = f1.radio("Group photos by", ["Color", "Brightness"], horizontal=True)
label_choice = f2.selectbox("Photo type", list(LABELS))
metro_choice = f3.selectbox("Metro area", ["All metros"] + sorted(photos.metro.unique()))

df = photos
if LABELS[label_choice]:
    df = df[df.label == LABELS[label_choice]]
if metro_choice != "All metros":
    df = df[df.metro == metro_choice]
if df.empty:
    st.info("No photos match these filters.")
    st.stop()

if group_by == "Color":
    field, order, fills, x_title = "color", COLOR_ORDER, COLOR_FILL, "Dominant color of photo"
else:
    field, order, fills, x_title = "bright_group", BRIGHT_ORDER, BRIGHT_FILL, "Photo brightness (fifths of all photos)"

# ---------------------------------------------------------------- headline numbers
means = df.groupby(field).stars.mean().reindex(order).dropna()
c1, c2, c3 = st.columns(3)
c1.metric("Photos in view", f"{len(df):,}")
c2.metric(f"Highest average — {means.idxmax()}", f"{means.max():.2f} ★")
c3.metric(f"Lowest average — {means.idxmin()}", f"{means.min():.2f} ★")

# ---------------------------------------------------------------- box plot
st.subheader(f"Business rating by {group_by.lower()} of photo")

stats = (
    df.groupby(field).stars
    .describe(percentiles=[0.25, 0.5, 0.75])
    .rename(columns={"25%": "q1", "50%": "median", "75%": "q3"})
    .reindex(order).dropna(subset=["count"]).reset_index()
)
iqr = stats.q3 - stats.q1
stats["lo"] = [df.loc[(df[field] == g) & (df.stars >= q1 - 1.5 * i), "stars"].min()
               for g, q1, i in zip(stats[field], stats.q1, iqr)]
stats["hi"] = [df.loc[(df[field] == g) & (df.stars <= q3 + 1.5 * i), "stars"].max()
               for g, q3, i in zip(stats[field], stats.q3, iqr)]
stats["n_label"] = stats["count"].map(lambda n: f"n = {n:,.0f}")
stats["few"] = stats["count"] < 30
shown = [g for g in order if g in set(stats[field])]

x = alt.X(f"{field}:N", title=x_title, sort=shown, axis=alt.Axis(labelAngle=0, labelFontSize=12))
y_scale = alt.Scale(domain=[0.8, 5.2], nice=False)
tooltip = [
    alt.Tooltip(f"{field}:N", title=group_by),
    alt.Tooltip("count:Q", title="Photos", format=","),
    alt.Tooltip("mean:Q", title="Average rating", format=".2f"),
    alt.Tooltip("median:Q", title="Median rating", format=".1f"),
    alt.Tooltip("q1:Q", title="25th percentile", format=".1f"),
    alt.Tooltip("q3:Q", title="75th percentile", format=".1f"),
]
base = alt.Chart(stats).encode(x=x, tooltip=tooltip)
fill = alt.Color(f"{field}:N", scale=alt.Scale(domain=list(fills), range=list(fills.values())),
                 legend=None)

whisker = base.mark_rule(color="#444", strokeWidth=1.5).encode(
    y=alt.Y("lo:Q", title="Business average rating (★)", scale=y_scale,
            axis=alt.Axis(values=[1, 2, 3, 4, 5])),
    y2="hi:Q",
)
caps = alt.layer(
    base.mark_tick(color="#444", size=22, thickness=1.5).encode(y="lo:Q"),
    base.mark_tick(color="#444", size=22, thickness=1.5).encode(y="hi:Q"),
)
box = base.mark_bar(size=48, stroke="#444", strokeWidth=1, cornerRadius=3, opacity=0.85).encode(
    y="q1:Q", y2="q3:Q", color=fill
)
median_halo = base.mark_tick(color="white", size=48, thickness=5).encode(y="median:Q")
median = base.mark_tick(color="#111", size=48, thickness=2.5).encode(y="median:Q")
mean_pt = base.mark_point(shape="diamond", filled=True, size=90, color="white",
                          stroke="#111", strokeWidth=1.5).encode(y="mean:Q")
mean_lbl = base.mark_text(dx=30, align="left", fontSize=12, color="#222").encode(
    y="mean:Q", text=alt.Text("mean:Q", format=".2f")
)
n_lbl = base.mark_text(dy=14, fontSize=11, color="#666").encode(
    y=alt.datum(1), text="n_label:N"
)

chart = alt.layer(whisker, caps, box, median_halo, median, mean_pt, mean_lbl, n_lbl).properties(height=460)
st.altair_chart(chart, width="stretch")
st.caption(
    "Box = middle 50% of photos; black line = median; ◆ = average (number beside it); "
    "whiskers reach the lowest/highest ratings within 1.5× the box height. Ratings are each "
    "business's overall Yelp average, so they move in half-star steps — that's why many "
    "boxes share edges. A business with many photos counts once per photo."
)
if stats.few.any():
    st.caption("⚠️ Groups with fewer than 30 photos: " + ", ".join(stats.loc[stats.few, field]) +
               " — read those boxes with caution.")

# ---------------------------------------------------------------- examples
if group_by == "Color":
    with st.expander("What do the color groups look like? Example photos"):
        ex_dir = DATA / "photo_examples"
        for color in COLOR_ORDER:
            slug = color.lower().replace(" / ", "_")
            files = sorted(ex_dir.glob(f"{slug}__*.jpg"))
            if not files:
                continue
            st.markdown(f"**{color}**")
            st.image([str(f) for f in files], width=130)

st.caption(
    f"Source: Yelp Open Dataset photos — the {len(photos):,} photos in the repo's random "
    "photo parts (dataset/photos/), measured by prep_photos.py."
)
