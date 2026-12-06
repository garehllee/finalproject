# Yelp and the Pandemic

**Group 8:** Michele Hratko, Garrett Lee

How did the COVID-19 pandemic affect local businesses? We use Yelp reviews as a stand-in for
customer visits and follow them through 2020–2021 across 10 U.S. metro areas in the Yelp Open
Dataset: which kinds of business lost the most, which neighborhoods were hit hardest, and how
far activity fell short of what a model trained on pre-pandemic data expected.

## Running the app

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Pages

**The pandemic story**
1. **Pandemic Review Activity**: monthly reviews by type of business, and each type's busiest
   month of 2019 vs. 2021.
2. **Change by Neighborhood**: ZIP-code maps of each city, colored by income, % minority
   residents or COVID cases, with circles showing how far reviews fell from their 2019 peak.
3. **Alternate reality**: a scikit-learn model (`HistGradientBoostingRegressor`) trained on
   2014–2019 reviews predicts 2020–21 as if the pandemic never happened, and compares the
   prediction with reality.

**Sketches** (earlier explorations): reviews vs. population by metro and county, review length
by star rating, and business rating by photo color.

## Data sources
- [Yelp Open Dataset](https://business.yelp.com/data/resources/open-dataset/): businesses,
  reviews and photos, filtered to 10 U.S. metro areas. Stored as split archive parts in `dataset/`.
- U.S. Census American Community Survey 2015–2019, ZIP-level income and race/ethnicity, via
  [CLIF-REFER](https://github.com/petergraffy/CLIF-REFER) (Apache-2.0); ZIP outlines from
  [OpenDataDE](https://github.com/OpenDataDE/State-zip-code-GeoJSON); Indigenous share from the
  2010 Census via [uszipcode](https://github.com/MacHu-GWU/uszipcode-project).
- COVID-19 cases by county: [The New York Times](https://github.com/nytimes/covid-19-data).
- County population and income (2018): Census / USDA ERS via
  [JieYingWu/COVID-19_US_County-level_Summaries](https://github.com/JieYingWu/COVID-19_US_County-level_Summaries).

The app reads small pre-built files in `dataset/processed/` and `dataset/census/`. The `prep_*.py`
scripts rebuild them from the raw sources (see the notes at the top of each script).

## Video Submission
https://drive.google.com/file/d/1KhxnDSoGZmaFV5BjtME8KgO-mpiSgdre/view?usp=sharing
