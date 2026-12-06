"""Shared data, colors and the scikit-learn forecast for the pandemic-story pages."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "dataset"
PROC = DATA / "processed"
CENSUS = DATA / "census"

LAST_MONTH = "2021-12"  # the Yelp snapshot stops mid-January 2022, so Jan 2022 is incomplete

# Fixed sector order + colors, so a sector keeps its color whatever is checked.
SECTORS = [
    "Restaurants (sit-down)", "Fast food & pizza", "Coffee, bakery & dessert", "Bars & nightlife",
    "Grocery & specialty food", "Hotels & travel", "Arts, events & venues", "Gyms & fitness",
    "Beauty & spas", "Health & medical", "Retail shopping", "Home & auto services", "Other",
]
SECTOR_COLORS = [
    "#1f77b4", "#ff7f0e", "#8c564b", "#9467bd", "#2ca02c", "#17becf", "#e377c2",
    "#bcbd22", "#d62728", "#7f7f7f", "#aec7e8", "#98df8a", "#c7c7c7",
]
FOOD = SECTORS[:4]


@st.cache_data
def monthly():
    m = pd.read_csv(PROC / "monthly_sector_metro.csv")
    m = m[m.month <= LAST_MONTH].copy()
    m["date"] = pd.to_datetime(m.month + "-01")
    return m


@st.cache_data
def zip_data():
    z = pd.read_csv(PROC / "zip_monthly.csv", dtype={"zip": str})
    z["zip"] = z.zip.str.zfill(5)
    z = z[z.month <= LAST_MONTH]
    demo = pd.read_csv(CENSUS / "zip_demographics.csv", dtype={"zip": str})
    demo["zip"] = demo.zip.str.zfill(5)
    covid = pd.read_csv(CENSUS / "covid_county_monthly.csv")
    shapes = json.loads((PROC / "zip_shapes_yelp.json").read_text())
    for f in shapes["features"]:
        f["properties"]["zip"] = f["properties"]["zip"].zfill(5)
    return z, demo, covid, shapes


# ------------------------------------------------------------------ the predictive model
# One model for all metro x sector series. Target: log(reviews in a month). Features use
# only information from h years earlier (h = 1 for 2020, 2 for 2021), so every forecast
# for 2020-21 is built from 2019-or-earlier data: "what if the pandemic never happened".

MIN_SERIES_REVIEWS = 100  # series with fewer reviews in 2018-19 are too noisy to model


def _rows(wide, years, h):
    rows = []
    for (metro, sector), s in wide.iterrows():
        for y in years:
            yr = lambda k: s[[f"{k}-{mm:02d}" for mm in range(1, 13)]].sum()
            growth = np.log((yr(y - h) + 1) / (yr(y - h - 1) + 1))
            for mm in range(1, 13):
                col = lambda k: s.get(f"{k}-{mm:02d}", 0)
                rows.append(dict(
                    metro=metro, sector=sector, month=f"{y}-{mm:02d}", moy=mm,
                    lag1=np.log1p(col(y - h)), lag2=np.log1p(col(y - h - 1)),
                    lag3=np.log1p(col(y - h - 2)), growth=growth,
                    y=np.log1p(col(y)),
                ))
    return pd.DataFrame(rows)


def _design(df, columns=None):
    X = pd.concat([
        pd.get_dummies(df[["metro", "sector"]]),
        pd.get_dummies(df.moy.astype(str), prefix="moy"),
        df[["lag1", "lag2", "lag3", "growth"]],
    ], axis=1).astype(float)
    return X if columns is None else X.reindex(columns=columns, fill_value=0.0)


def _fit(train):
    from sklearn.ensemble import HistGradientBoostingRegressor

    X = _design(train)
    model = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=250, random_state=0)
    return model.fit(X, train.y), X.columns


@st.cache_resource(show_spinner="Training the forecast model ...")
def forecast():
    """Returns (table of actual vs. predicted per metro x sector x month, backtest metrics)."""
    from sklearn.metrics import r2_score

    m = monthly()
    wide = m.pivot_table(index=["metro", "sector"], columns="month", values="reviews",
                         aggfunc="sum", fill_value=0)
    base = wide[[c for c in wide.columns if c.startswith(("2018", "2019"))]].sum(axis=1)
    wide = wide[base >= MIN_SERIES_REVIEWS]

    out, metrics = [], {}
    # 1) backtest: pretend it is the end of 2018 and forecast 2019 (1 year) and 2019 (2 years)
    for h in (1, 2):
        tr = _rows(wide, range(2013 + h, 2019), h)
        te = _rows(wide, [2019], h)
        model, cols = _fit(tr)
        pred = np.expm1(model.predict(_design(te, cols)))
        act = np.expm1(te.y.values)
        metrics[f"{h}-year-ahead backtest (2019)"] = {
            "median error per series-month": float(np.median(np.abs(pred - act) / np.maximum(act, 1))),
            "total predicted / actual": float(pred.sum() / act.sum()),
            "R² (log scale)": float(r2_score(te.y, np.log1p(pred))),
        }
        if h == 1:
            out.append(te.assign(predicted=pred, actual=act, kind="backtest"))
    # 2) the real thing: train on everything up to 2019, forecast 2020 (h=1) and 2021 (h=2)
    for h, year in ((1, 2020), (2, 2021)):
        tr = _rows(wide, range(2013 + h, 2020), h)
        te = _rows(wide, [year], h)
        model, cols = _fit(tr)
        pred = np.expm1(model.predict(_design(te, cols)))
        out.append(te.assign(predicted=pred, actual=np.expm1(te.y.values), kind="forecast"))
    res = pd.concat(out)[["metro", "sector", "month", "kind", "predicted", "actual"]]
    res["date"] = pd.to_datetime(res.month + "-01")
    return res, metrics, len(wide)
