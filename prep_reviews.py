"""Sample Yelp reviews for the "What's in a review?" page.

Streams every review in dataset/yelp_dataset.tar.part_* (~7 million) and keeps a
uniform random sample of --limit of them (reservoir sampling, fixed --seed).

Run:  python prep_reviews.py            # 200,000 random reviews, a few minutes
Output: dataset/processed/review_sample.csv
"""
import argparse
import glob
import io
import json
import random
import tarfile
from pathlib import Path

import pandas as pd

from prep_data import DATASET, OUT, _Parts


def parse(line):
    r = json.loads(line)
    return {
        "business_id": r["business_id"],
        "stars": int(r["stars"]),
        "words": len(r["text"].split()),
        "useful": r["useful"],
        "funny": r["funny"],
        "cool": r["cool"],
        "year": int(r["date"][:4]),
    }


def read_reviews(limit, seed):
    parts = sorted(glob.glob(str(DATASET / "yelp_dataset.tar.part_*")))
    stream = io.BufferedReader(_Parts(parts), buffer_size=1 << 20)
    rng = random.Random(seed)
    sample, seen = [], 0
    with tarfile.open(fileobj=stream, mode="r|*") as tar:
        for member in tar:
            if not member.name.endswith("yelp_academic_dataset_review.json"):
                continue
            f = tar.extractfile(member)
            try:
                for line in f:
                    # reservoir sampling: every review has an equal chance of being kept
                    if seen < limit:
                        sample.append(parse(line))
                    else:
                        j = rng.randrange(seen + 1)
                        if j < limit:
                            sample[j] = parse(line)
                    seen += 1
                    if seen % 1_000_000 == 0:
                        print(f"  {seen:,} reviews read")
            except (EOFError, tarfile.ReadError):
                print("  warning: archive ends early -- some dataset parts are missing")
            break
    print(f"Read {seen:,} reviews, kept a random {len(sample):,}")
    return pd.DataFrame(sample)


def business_lookup():
    """business_id -> metro + restaurant flag (re-uses prep_data's matching)."""
    from prep_data import assign_metro, load_businesses

    b = load_businesses()
    b["is_restaurant"] = b.categories.fillna("").str.contains(r"\bRestaurants\b")
    b = assign_metro(b)
    return b[["business_id", "metro", "is_restaurant"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200_000)
    ap.add_argument("--seed", type=int, default=839)
    args = ap.parse_args()
    reviews = read_reviews(args.limit, args.seed)
    reviews = reviews.merge(business_lookup(), on="business_id", how="inner")
    reviews.drop(columns=["business_id"]).to_csv(OUT / "review_sample.csv", index=False)
    print(f"Wrote {len(reviews):,} reviews")
    print(reviews.groupby("stars").words.describe().round(0))


if __name__ == "__main__":
    main()
