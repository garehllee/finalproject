"""Page 3: Does the color of a business's photos go with its rating?
(data built by prep_photos.py from the photo parts in dataset/photos/)"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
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

st.title("Do photo color and brightness relate to business ratings?")
st.markdown(
    "Each Yelp photo is grouped by its **dominant color** (or as *neutral* if it's mostly "
    "grey, white or black) or by its brightness. Each box shows the ratings of the businesses "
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
stats["few"] = stats["count"] < 30
shown = [g for g in order if g in set(stats[field])]

chart = go.Figure()
for _, row in stats.iterrows():
    group = row[field]
    chart.add_trace(go.Box(
        x=[group], q1=[row.q1], median=[row["median"]], q3=[row.q3],
        lowerfence=[row.lo], upperfence=[row.hi], mean=[row["mean"]],
        boxmean=True, boxpoints=False, width=0.48, fillcolor=fills[group],
        line_color="#444", hoverinfo="skip",
    ))

# A transparent bar captures clicks even when a box has zero height.
chart.add_trace(go.Bar(
    x=shown, y=[4.4] * len(shown), base=0.8, width=0.48,
    marker_color="rgba(0,0,0,0.01)", customdata=stats[["count", "mean", "median", "q1", "q3"]],
    hovertemplate=(
        "<b>%{x}</b><br>Photos: %{customdata[0]:,.0f}<br>"
        "Average rating: %{customdata[1]:.2f} ★<br>"
        "Median rating: %{customdata[2]:.1f} ★<br>"
        "Middle 50%: %{customdata[3]:.1f}–%{customdata[4]:.1f} ★<extra></extra>"
    ),
))
chart.update_layout(
    height=460, showlegend=False, clickmode="event+select",
    xaxis=dict(title=x_title, categoryorder="array", categoryarray=shown),
    yaxis=dict(title="Business average rating (★)", range=[0.8, 5.2], dtick=1),
)

st.caption("Click a box to see example photos from that group.")
event = st.plotly_chart(
    chart, use_container_width=True, key=f"photo_chart_{field}",
    on_select="rerun", selection_mode="points",
)
st.caption(
    "Box = middle 50% of photos; solid line = median; dashed line = average; "
    "whiskers reach the lowest/highest ratings within 1.5× the box height. Ratings are each "
    "business's overall Yelp average, so they move in half-star steps — that's why many "
    "boxes share edges. A business with many photos counts once per photo."
)
if stats.few.any():
    st.caption("⚠️ Groups with fewer than 30 photos: " + ", ".join(stats.loc[stats.few, field]) +
               " — read those boxes with caution.")

# ---------------------------------------------------------------- examples
selected = event["selection"]["points"]
group = selected[-1].get("x") if selected else None


def example_files(category):
    slug = category.lower().replace(" / ", "_").replace(" ", "_")
    prefix = "" if group_by == "Color" else "brightness_"
    return sorted((DATA / "photo_examples").glob(f"{prefix}{slug}__*.jpg"))


if group in shown:
    st.subheader(f"Example photos — {group}")
    files = example_files(group)
    if files:
        st.image([str(f) for f in files], width=130)
        st.caption("Examples come from the full photo sample, across metros and photo types.")
    else:
        st.info("No example photos are available for this group.")

with st.expander(f"What do the {group_by.lower()} groups look like? Example photos"):
    for category in order:
        files = example_files(category)
        if files:
            st.markdown(f"**{category}**")
            st.image([str(f) for f in files], width=130)

st.caption(
    f"Source: Yelp Open Dataset photos — the {len(photos):,} photos in the repo's random "
    "photo parts (dataset/photos/), measured by prep_photos.py."
)
