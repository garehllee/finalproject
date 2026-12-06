# Who leaves Yelp reviews?

Streamlit app with two pages:
- **Reviews vs. population** (`views/reviews_map.py`) – reviews per resident by metro, and a county-level zoom shaded by income.
- **What's in a review?** (`views/review_length.py`) – review length by star rating.
- **Photo colors** (`views/photo_colors.py`) – business rating by the dominant color / brightness of its photos.

The app's prepared datasets are filtered to businesses in 10 selected U.S. metro areas; results do not represent the full Yelp dataset.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Data
- `dataset/yelp_dataset.tar.part_*` – the split Yelp Open Dataset archive (source).
- `dataset/census/county_population_income_2018.csv` – 2018 county population + median household income (Census / USDA ERS, via the JieYingWu/COVID-19_US_County-level_Summaries repo).
- `dataset/census/us-10m.json` – US state/county TopoJSON (vega-datasets).
- `dataset/processed/*.csv` – small files the app reads. Rebuild with `python prep_data.py` (streams the business JSON out of the archive parts, matches each business to a county, joins census data).
- `dataset/processed/monthly_sector_metro.csv`, `zip_monthly.csv`, `zip_shapes_yelp.json` – monthly review counts for the pandemic-story pages. Rebuild with `python prep_story.py` (~1 min).
- `dataset/census/zip_demographics.csv`, `zip_shapes.json`, `covid_county_monthly.csv` – ZIP-level income and race/ethnicity (ACS 2015–19), ZIP outlines, and NYT county COVID cases. Rebuild with `python prep_census_zip.py` (sources listed at the top of that file).
- `dataset/processed/review_sample.csv` – a random 200k of the ~7M reviews. Rebuild with `python prep_reviews.py`.
- `dataset/processed/photo_colors.csv` + `photo_examples/` – dominant color of every photo in `dataset/photos/photos.part_*.tar`. Rebuild with `python prep_photos.py` (re-run it after pushing more photo parts).

### Photos
Yelp's photo download (`Yelp-Photos.zip`, ~7.5 GB) is too big for GitHub. `split_photos.py` shuffles the photos
(fixed seed, so it's repeatable) and packs them into 90 MB tar parts. Because the order is random, **any first few
parts are a representative random sample** -- push only as many as you need.

```bash
python split_photos.py ~/Downloads/Yelp-Photos.zip                  # all ~200k photos, shuffled (~80 parts)
python split_photos.py ~/Downloads/Yelp-Photos.zip --sample 20000   # just a random 20k (~8 parts)
```

Output in `dataset/yelp_photos/` by default (this repo keeps them in `dataset/photos/`, use `--out dataset/photos`): `photos.json` (all photo metadata), `photo_parts.csv` (photo -> part),
`photos.part_000.tar`, ... Push parts in batches of ~15 (GitHub rejects pushes over ~2 GB).

See `DESIGN_NOTES.md` for the titles, filters and other choices on the pandemic-story pages, and where to change them.
