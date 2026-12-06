import streamlit as st

import design

st.set_page_config(page_title="Yelp and the Pandemic", layout="wide")
design.enable()  # chart typography (page typography lives in .streamlit/config.toml)

page = st.navigation({
    "The pandemic story": [
        st.Page("views/p1_collapse.py", title="1 · When the reviews stopped", icon=":material/show_chart:", default=True),
        st.Page("views/p2_neighborhoods.py", title="2 · Neighborhoods", icon=":material/map:"),
        st.Page("views/p3_forecast.py", title="3 · What should have happened", icon=":material/model_training:"),
    ],
    "Sketches": [
        st.Page("views/reviews_map.py", title="Reviews vs. population", icon=":material/public:"),
        st.Page("views/review_length.py", title="What's in a review?", icon=":material/rate_review:"),
        st.Page("views/photo_colors.py", title="Photo colors", icon=":material/palette:"),
    ],
})
page.run()
