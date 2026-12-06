"""Build the ZIP-level census + COVID inputs for the "Neighborhoods" page.

Outputs (small, committed to the repo so the app never needs the big sources):
    dataset/census/zip_demographics.csv   one row per ZIP near a Yelp metro
    dataset/census/zip_shapes.json        GeoJSON outlines for those ZIPs (simplified)
    dataset/census/covid_county_monthly.csv  new COVID cases per county per month

Sources (download once, then point the flags at them):
  --acs     ZCTA-level ACS 5-year (2015-2019) estimates: income, % Black / Asian / Hispanic.
            File: zcta_acs_community_covariates_2005_2023.csv.gz from
            https://github.com/petergraffy/CLIF-REFER (exposome/zcta/), Apache-2.0,
            derived from U.S. Census Bureau ACS tables.
  --zipdb   uszipcode "comprehensive" SQLite database (ZIP outlines, county, and the
            American Indian / Alaska Native share, which the ACS file lacks; 2010 Census).
            https://github.com/MacHu-GWU/uszipcode-project/releases/download/1.0.1.db/comprehensive_db.sqlite
  --zcta    folder with Census 2010 ZCTA outlines per state (*_zip_codes_geo.min.json) from
            https://github.com/OpenDataDE/State-zip-code-GeoJSON  (preferred over the uszipcode
            outlines, a few of which are broken slivers). Optional.
  --nyt     folder with NYT COVID county files us-counties-2020/2021/2022.csv from
            https://github.com/nytimes/covid-19-data

Run:  python prep_census_zip.py --acs <file> --zipdb <file> --zcta <folder> --nyt <folder>
"""
import argparse
import glob
import json
import sqlite3
import zlib

import numpy as np
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.geometry.polygon import orient

from prep_data import CENSUS, METROS, MAX_KM_FROM_METRO, haversine_km

ACS_YEAR = 2019  # the 2015-2019 ACS: the last pre-pandemic picture


def census_zcta(folder):
    """ZIP -> (geometry, interior lat, interior lon) from Census ZCTA GeoJSON files."""
    out = {}
    for path in glob.glob(f"{folder}/*.json"):
        for f in json.load(open(path))["features"]:
            p = f["properties"]
            out[p["ZCTA5CE10"]] = (shape(f["geometry"]), float(p["INTPTLAT10"]), float(p["INTPTLON10"]))
    return out


def clean(geom):
    geom = geom.simplify(0.0008, preserve_topology=True)
    # d3 / Vega draw lon-lat rings on a sphere and need clockwise outer rings;
    # a counter-clockwise ring would be drawn as "the whole world minus this ZIP".
    if geom.geom_type == "MultiPolygon":
        return MultiPolygon([orient(g, sign=-1.0) for g in geom.geoms])
    return orient(geom, sign=-1.0)


def zips_near_metros(db, zcta):
    rows = db.execute(
        "select zipcode, lat, lng, county, state, population, polygon, population_by_race "
        "from comprehensive_zipcode where polygon is not null and lat is not null"
    ).fetchall()
    out, shapes = [], {}
    names = [m for m in METROS if m != "Edmonton"]
    for z, lat, lng, county, state, pop, poly, race in rows:
        d = [haversine_km(lat, lng, *METROS[m]) for m in names]
        i = int(np.argmin(d))
        if d[i] > MAX_KM_FROM_METRO:
            continue
        r = {}
        if race:
            r = {v["x"]: v["y"] for v in json.loads(zlib.decompress(race))[0]["values"]}
        tot = sum(r.values())
        out.append(dict(zip=z, metro=names[i], lat=lat, lon=lng, county=county, state=state,
                        pct_aian_2010=r.get("American Indian Or Alaskan Native", 0) / tot if tot else np.nan))
        if z in zcta:
            geom, out[-1]["lat"], out[-1]["lon"] = zcta[z]
        else:
            ring = json.loads(zlib.decompress(poly))
            if isinstance(ring[0][0], list):  # several separate pieces
                geom = MultiPolygon([Polygon(r) for r in ring if len(r) >= 4])
            else:
                geom = Polygon(ring)
        shapes[z] = clean(geom)
    return pd.DataFrame(out), shapes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--acs", required=True)
    ap.add_argument("--zipdb", required=True)
    ap.add_argument("--zcta", default=None)
    ap.add_argument("--nyt", required=True)
    a = ap.parse_args()

    z, shapes = zips_near_metros(sqlite3.connect(a.zipdb), census_zcta(a.zcta) if a.zcta else {})

    acs = pd.read_csv(a.acs, dtype={"zip": str})
    acs = acs[acs.analysis_year == ACS_YEAR][
        ["zip", "total_population", "median_household_income", "pct_black", "pct_asian", "pct_hispanic"]]
    z = z.merge(acs, on="zip", how="inner")
    z.loc[z.median_household_income < 0, "median_household_income"] = np.nan  # Census "no estimate" code
    # "% minority" as defined for this project: Black + Indigenous + Hispanic + Asian.
    # (Hispanic is an ethnicity, so a few people are counted twice -> capped at 100%.)
    z["pct_minority"] = (z.pct_black + z.pct_asian + z.pct_hispanic + z.pct_aian_2010.fillna(0)).clip(upper=1)

    # county FIPS from county name + state, using the county table already in the repo
    cty = pd.read_csv(CENSUS / "county_population_income_2018.csv")
    z = z.merge(cty[["fips", "state", "county"]], on=["state", "county"], how="left")
    z = z[z.total_population >= 200]
    z.to_csv(CENSUS / "zip_demographics.csv", index=False)

    feats = [{"type": "Feature", "properties": {"zip": k}, "geometry": mapping(shapes[k])}
             for k in z.zip if k in shapes]
    gj = json.dumps({"type": "FeatureCollection", "features": feats})
    (CENSUS / "zip_shapes.json").write_text(gj)
    print(f"{len(z)} ZIPs, shapes {len(gj) / 1e6:.1f} MB")

    # NYT counts are cumulative by day -> new cases per calendar month
    cv = pd.concat(pd.read_csv(f"{a.nyt}/us-counties-{y}.csv", dtype={"fips": "Int64"})
                   for y in (2020, 2021, 2022))
    cv = cv.dropna(subset=["fips"])
    cv = cv[cv.fips.isin(z.fips.dropna().astype(int).unique())]
    cv["ym"] = cv.date.str[:7]
    last = cv.sort_values("date").groupby(["fips", "ym"]).cases.last().unstack(fill_value=np.nan)
    last = last.ffill(axis=1).fillna(0)
    new = last.diff(axis=1).fillna(last).clip(lower=0).stack().rename("new_cases").reset_index()
    new = new.merge(cty[["fips", "population"]], on="fips")
    new["cases_per_100k"] = new.new_cases / new.population * 1e5
    new[new.ym <= "2022-12"].to_csv(CENSUS / "covid_county_monthly.csv", index=False)
    print("covid rows", len(new))


if __name__ == "__main__":
    main()
