# Design notes: the pandemic-story pages

Every choice below was a judgment call, and every one is easy to change. Each item names the file and
what to edit.

## Typography (PP Mori)
Where it lives:
- `.streamlit/config.toml`: page text, headings, widgets, and the `@font-face` rules.
- `design.py`: chart text for Altair. Plotly picks up the theme font automatically.
- `prep_fonts.py`: builds the web fonts from `type/*.otf` into `static/fonts/`.

**Files shipped (about 94 KB total, down from 660 KB of OTFs):**

| Weight | Used for |
|---|---|
| Regular 400 | Body text, labels, chart ticks |
| Regular Italic 400 | *Emphasis* |
| SemiBold 600 | Headings h2–h6, **bold** text, chart titles, legend titles |
| ExtraBold 800 | The page title (h1) only |

- **Book 300 and ExtraLight 100 are not shipped.** Each extra weight is another download, and thin
  cuts are hard to read at text sizes. They stay in `type/`; to use one, add it to `FILES` in
  `prep_fonts.py` and add a `[[theme.fontFaces]]` block.

**Web-font practices applied:**
- WOFF2 compression.
- Subset to the Latin character range, with a matching `unicodeRange`, so other characters fall
  back to the system font instead of showing a missing-glyph box.
- A system-font fallback stack, so text is readable before PP Mori loads.
- SemiBold registered for the whole 500–700 range, so bold text gets the real SemiBold cut, not
  faux bold or ExtraBold.

**Type scale.** "Major third" (each level ×1.25) on a 16 px base:

| Level | Size | Used for |
|---|---|---|
| h1 | 39 px | Page title |
| h2 | 31 px | Chart sections (`st.header`) |
| h3 | 25 px | Sub-sections (`st.subheader`) |
| h4 | 20 px | Data-driven headlines (`####`) |
| Body | 16 px | Text |
| Chart title | 16 px | |
| Axis and legend titles | 13 px | |
| Ticks and data labels | 12 px | |

**Known limits:**
- **Proportional digits.** PP Mori has no tabular-figure (`tnum`) feature, so the "1" is narrower
  than other digits and numbers in a column won't line up exactly.
- **Font loading.** Streamlit's `fontFaces` doesn't expose `font-display`, so on a slow connection
  text can briefly show in the fallback font.
- **License.** PP Mori is a commercial Pangram Pangram font. Check that its license covers web use
  and a public repo before publishing this.

## App structure (`app.py`)
- Two sidebar sections: **"The pandemic story"** holds pages 1–3, and **"Sketches"** holds the three
  earlier pages (Reviews vs. population, What's in a review?, Photo colors), unchanged.
- The browser tab title is "Yelp and the Pandemic".
- Page names in the sidebar: "1 · When the reviews stopped", "2 · Neighborhoods",
  "3 · What should have happened".

## Shared settings (`story_common.py`)
- **Sectors**: the 13 groups and the keyword rules that put each business into one are in
  `prep_story.py` (`SECTOR_RULES`). A business that matches several rules gets the first one that
  matches, so a bar that also sells pizza counts as "Bars & nightlife".
- **Sector colors** are fixed in `SECTORS` / `SECTOR_COLORS`, so a sector keeps its color whatever
  is checked. Thirteen colors is more than is ideal, which is why page 1 starts with only 5 checked.
- **Last month = Dec 2021** (`LAST_MONTH`). The Yelp snapshot stops partway through January 2022,
  and that partial month would look like a fake crash.

## Page 1: "When the reviews stopped" (`views/p1_collapse.py`)
- Intro text: "Monthly Yelp reviews across the 10 U.S. metro areas…"
- **Chart 1, "Reviews per month, by business sector"**
  - 13 checkboxes in 4 columns. The default is the 4 food sectors plus Beauty & spas.
  - The time-range slider defaults to Jan 2018 – Dec 2021, one point per month.
  - **Added (not in the sketch):** a "Y axis" toggle between raw counts and "Indexed (2019 average
    = 100)". Restaurants have about 10× the reviews of most sectors, so with raw counts the small
    sectors look flat.
  - **Added:** a dashed line at mid-March 2020 and a hover tooltip listing every checked sector.
- **Chart 2, "Busiest month of 2019 vs. busiest month of 2021"**
  - A dumbbell chart: a grey dot for the 2019 peak, a blue dot for the 2021 peak, and a % change
    label. Sorted from biggest drop to smallest.
  - The "Compare by" radio switches the Y axis between Sector and Location.
  - **Added:** a "Limit to…" filter on the *other* dimension. When comparing sectors you can pick
    locations, and when comparing locations you can pick sectors.
  - "Peak" means the single busiest calendar month of each year for that group.

## Page 2: "Which neighborhoods lost the most?" (`views/p2_neighborhoods.py`)
- **Filters**:
  - City dropdown, defaulting to Philadelphia.
  - "Shade ZIP codes by" radio: Median household income / % minority residents / COVID cases.
  - Month slider from Jan 2020 to Dec 2021, defaulting to Apr 2020.
  - **Added:** a "Businesses included" sector filter, defaulting to all.
- **Shading colors**: green for income, purple for % minority, orange for COVID.
- **Circles** sit at each ZIP's center.
  - **Size** = |% change| between the chosen month's reviews and that ZIP's busiest month of 2019
    (capped at 100%, on a fixed 0–100% scale so sizes compare across months and cities).
  - **Color**: black = below the 2019 peak, blue = at or above it.
  - Comparing against a *peak* makes almost every month look like a drop, even in a normal year.
    That is what the sketch asked for, but "same month of 2019" would be a fairer baseline if you
    want to change it.
- **Which ZIPs appear**: only ZIPs with at least 10 Yelp businesses (`prep_story.py`) and at least 5
  reviews in their busiest 2019 month (the page).
- **"% minority"** = Black + Hispanic + Asian + American Indian/Alaska Native.
  - Hispanic is an ethnicity, so some people are counted twice. The total is capped at 100%.
  - The Indigenous share comes from the 2010 Census because the ACS extract doesn't have it.
- **COVID cases** = new cases in the chosen month per 100,000 residents, at the **county** level. No
  ZIP-level source covers all 10 cities, so every ZIP in a county shows the same value.
- **Added:** two expanders.
  - A scatter plot of the shading variable vs. the % change for the current city and month.
  - "About the data on this page", with data notes and caveats.
- The map is a fixed 820×620 so the framing (computed from the ZIP locations) stays correct.

### Page 2 update: circle style + "All cities"
- Circles use a proportional-symbol style: pale see-through fill (#f4f4f4 at 55%), a thin dark-gray
  outline, a blue outline for ZIPs at/above their 2019 peak, and small circles drawn on top of big
  ones. They're larger than before (up to about 37 px across on the single-city map).
- The City dropdown has **"All cities"**: 10 small maps (3 per row) sharing one color scale and one
  circle scale, each titled with that city's overall change. The quarter comparison then ranks ZIPs
  *within their own city* before pooling, so a $60k ZIP in Boise isn't compared with one in Santa
  Barbara.

## Page 3: "What should have happened" (`views/p3_forecast.py`, model in `story_common.py`)
- **Model**: scikit-learn `HistGradientBoostingRegressor`.
  - It is trained live when the page first loads (about 5 s), then cached.
  - It predicts log(monthly reviews) for each city × sector from the same month 1–3 years
    earlier, last year's growth, month of year, city and sector.
  - Forecasts for 2020 and 2021 use only data from 2019 or earlier.
- Series with fewer than 100 reviews in 2018–19 are left out (`MIN_SERIES_REVIEWS`).
- **Filters**: Locations and Sectors multiselects, defaulting to all.
- **Headline numbers**: predicted reviews, actual reviews, and shortfall %.
- **Chart 1**: actual (solid blue) vs. prediction (dashed red), with the gap shaded red.
  - **Added:** a grey dashed "model check" line for 2019, predicted using only data through 2018,
    so viewers can see how accurate the model is in a normal year.
- **Chart 2, "Where was the shortfall biggest?"**: bars by Sector or Location (radio).
- **Model card** (expander): how the model works, plus a backtest table.
  - Median error is about 12–13% per series-month, and R² is about 0.97 on a log scale.
  - The model slightly over-predicts in a normal year, so the page says to read the shortfall as an
    upper-end estimate.

## Clarity pass (latest)
- Every chart has a **headline sentence computed from the data**, so it stays true under any
  filter (e.g. "In April 2020, reviews fell to 8%–44% of normal…"), plus a **"How to read this"**
  caption.
- Plain wording throughout: "type of business" instead of "sector", "Cities" instead of
  "Locations", "Expected without the pandemic" instead of "forecast".
- Page 1 now opens in **"% of normal (2019 = 100%)"** mode, with a 100% reference line and a
  "Lockdowns begin" label. Raw counts are still one click away.
- Page 2 has a blue "How to read the map" box. It also replaces the hidden scatter plot with a
  visible bar chart: ZIPs split into four equal groups by the coloring variable, showing the typical
  drop in each.
- Page 3's model card is in plain language first ("how much to trust it"), with the technical
  details below.

## Data pipeline
1. `prep_census_zip.py` builds `dataset/census/zip_demographics.csv`, `zip_shapes.json` and
   `covid_county_monthly.csv` from outside sources. The sources are listed in the file header and
   only need downloading if you want to rebuild.
2. `prep_story.py` builds `dataset/processed/monthly_sector_metro.csv`, `zip_monthly.csv` and
   `zip_shapes_yelp.json` from the Yelp archive parts. It takes about 1 minute.

All outputs are committed, so the app runs without re-running either script.

## Caveats worth keeping on the pages
- Reviews stand in for customer activity. They don't measure sales.
- Yelp reviewers skew affluent and often travel to review.
- ZIP-level demographics describe neighborhoods, not individual owners or customers.
