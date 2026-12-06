import streamlit as st

import design

st.set_page_config(page_title="Yelp and the Pandemic", layout="wide")
design.enable()  # chart typography (page typography lives in .streamlit/config.toml)
st.html("""
<style>
[data-testid="stSidebarNavLink"] > span:not(:last-child) {
    align-self: flex-start;
    margin-top: 0.2em;
}
[data-testid="stSidebarNavLink"] > span:last-child {
    min-width: 0;
    /* Keep the original outer spacing while tightening wrapped lines. */
    line-height: 1.7;
    padding-block: 0.15em;
    white-space: normal;
    overflow-wrap: break-word;
    text-overflow: clip;
}
/* Keep native radio inputs and keyboard behavior while filling the selected marker. */
[data-testid="stRadio"] label:has(input[type="radio"]:checked) > div:first-child {
    background-color: var(--st-primary-color, #1F6FB4);
}
[data-testid="stRadio"] label:has(input[type="radio"]:checked) > div:first-child > div {
    opacity: 0;
}
[data-testid="stMetricLabel"] p,
[data-testid="stMetricValue"] > div {
    white-space: normal;
    overflow-wrap: anywhere;
}
</style>
""")

page = st.navigation({
    "The pandemic story": [
        st.Page("views/p1_collapse.py", title="1. Pandemic Review Activity",
                icon=":material/show_chart:", default=True),
        st.Page("views/p2_neighborhoods.py", title="2. Change by Neighborhood", icon=":material/map:"),
        st.Page("views/p3_forecast.py", title="3. Alternate reality",
                icon=":material/model_training:"),
    ],
    "Sketches": [
        st.Page("views/reviews_map.py", title="Reviews vs. population", icon=":material/public:"),
        st.Page("views/review_length.py", title="What's in a review?", icon=":material/rate_review:"),
        st.Page("views/photo_colors.py", title="Photo colors", icon=":material/palette:"),
    ],
})
page.run()
