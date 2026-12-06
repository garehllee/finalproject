"""Monthly review counts for the pandemic-story pages.

Streams every review in dataset/yelp_dataset.tar.part_* and counts reviews per
business per month (only business_id and date are read, so it is fairly quick).

Outputs (dataset/processed/):
    monthly_sector_metro.csv  month x metro x business sector -> reviews   (Page 1, Page 3)
    zip_monthly.csv           month x ZIP x sector -> reviews, 2019 onward (Page 2)
    zip_shapes_yelp.json      ZIP outlines, only ZIPs with Yelp businesses (Page 2)

Needs dataset/census/zip_demographics.csv + zip_shapes.json (run prep_census_zip.py first).
Run:  python prep_story.py
"""
import glob
import io
import json
import re
import tarfile

import numpy as np
import pandas as pd

from prep_data import CENSUS, DATASET, OUT, _Parts, assign_metro, load_businesses

# Business sectors. A business with several matching categories gets the FIRST rule
# that matches (e.g. a bar that also serves pizza counts as "Bars & nightlife").
SECTOR_RULES = [
    ("Bars & nightlife", r"Bars|Nightlife|Pubs|Breweries|Wine Bars|Lounges"),
    ("Fast food & pizza", r"Fast Food|Pizza|Burgers|Chicken Wings|Hot Dogs"),
    ("Coffee, bakery & dessert", r"Coffee|Cafes|Bakeries|Desserts|Ice Cream|Juice Bars|Donuts|Bagels"),
    ("Restaurants (sit-down)", r"Restaurants|Food Trucks|Caterers"),
    ("Grocery & specialty food", r"Grocery|Convenience|Specialty Food|Butcher|Seafood Markets|Farmers"),
    ("Hotels & travel", r"Hotels|Travel|Airport|Tours|Vacation|Bed & Breakfast|Transportation|Car Rental"),
    ("Gyms & fitness", r"Gyms|Fitness|Yoga|Pilates|Trainers|Martial Arts|Dance Studios"),
    ("Arts, events & venues", r"Arts & Entertainment|Event Planning|Music Venues|Theater|Museums|Cinema|Performing Arts|Venues"),
    ("Health & medical", r"Health & Medical|Doctors|Dentists|Hospitals|Urgent Care|Medical"),
    ("Beauty & spas", r"Beauty|Hair Salons|Nail|Spas|Massage|Barbers"),
    ("Retail shopping", r"Shopping|Fashion|Clothing|Books|Department Stores|Home & Garden|Jewelry|Furniture"),
    ("Home & auto services", r"Home Services|Automotive|Auto Repair|Contractors|Plumbing|Cleaning|Real Estate"),
]


def assign_sector(b):
    cat = b.categories.fillna("")
    sector = np.full(len(b), "Other", dtype=object)
    for name, pat in reversed(SECTOR_RULES):  # reversed -> earlier rules win
        sector[cat.str.contains(pat).values] = name
    b["sector"] = sector
    return b


BID = re.compile(rb'"business_id":"([^"]+)"')
DATE = re.compile(rb'"date":"(\d{4}-\d{2})')


def count_reviews(keep_ids):
    parts = sorted(glob.glob(str(DATASET / "yelp_dataset.tar.part_*")))
    stream = io.BufferedReader(_Parts(parts), buffer_size=1 << 20)
    counts, seen = {}, 0
    with tarfile.open(fileobj=stream, mode="r|*") as tar:
        for member in tar:
            if not member.name.endswith("yelp_academic_dataset_review.json"):
                continue
            for line in tar.extractfile(member):
                seen += 1
                bid = BID.search(line).group(1).decode()
                if bid in keep_ids:
                    key = (bid, DATE.search(line).group(1).decode())
                    counts[key] = counts.get(key, 0) + 1
                if seen % 1_000_000 == 0:
                    print(f"  {seen:,} reviews read")
            break
    s = pd.Series(counts)
    s.index.names = ["business_id", "month"]
    return s.rename("reviews").reset_index()


def main():
    print("Reading businesses ...")
    b = assign_sector(assign_metro(load_businesses()))
    b["zip"] = b.postal_code.astype(str).str[:5]
    print("Counting reviews per business per month ...")
    c = count_reviews(set(b.business_id)).merge(b[["business_id", "metro", "sector", "zip"]], on="business_id")

    m = c.groupby(["month", "metro", "sector"]).reviews.sum().reset_index()
    m.to_csv(OUT / "monthly_sector_metro.csv", index=False)
    print("monthly_sector_metro:", len(m), "rows, months", m.month.min(), "to", m.month.max())

    demo = pd.read_csv(CENSUS / "zip_demographics.csv", dtype={"zip": str})
    demo["zip"] = demo.zip.str.zfill(5)
    z = c[(c.month >= "2019-01") & c.zip.isin(demo.zip)]
    z = z.groupby(["month", "metro", "zip", "sector"]).reviews.sum().reset_index()
    # keep ZIPs that were really part of the Yelp picture: >= 10 businesses
    nbiz = b[b.zip.isin(demo.zip)].groupby("zip").size()
    z = z[z.zip.isin(nbiz[nbiz >= 10].index)]
    z.to_csv(OUT / "zip_monthly.csv", index=False)
    print("zip_monthly:", len(z), "rows,", z.zip.nunique(), "ZIPs")

    shapes = json.loads((CENSUS / "zip_shapes.json").read_text())
    keep = set(z.zip)
    shapes["features"] = [f for f in shapes["features"] if f["properties"]["zip"].zfill(5) in keep]
    (OUT / "zip_shapes_yelp.json").write_text(json.dumps(shapes))
    print("shapes kept:", len(shapes["features"]))


if __name__ == "__main__":
    main()
