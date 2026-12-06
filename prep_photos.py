"""Measure color and brightness of every Yelp photo in dataset/photos/ for the
photo analysis page.

Reads the photos.part_*.tar files made by split_photos.py (whatever parts are in the
repo -- they are random samples, so any number of parts works), plus photos.json.

Run:  python prep_photos.py          # ~40k photos: a few minutes
Output:
    dataset/processed/photo_colors.csv        one row per photo
    dataset/processed/photo_examples/*.jpg    example photos per color and brightness group
"""
import io
import json
import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).parent
PHOTOS = ROOT / "dataset" / "photos"
OUT = ROOT / "dataset" / "processed"
EXAMPLES = OUT / "photo_examples"
EXAMPLES_PER_GROUP = 6
BRIGHTNESS_GROUPS = ["Darkest", "Dark", "Medium", "Bright", "Brightest"]

# Hue bins in degrees, red -> purple. Red wraps around 0.
HUE_BINS = [
    ("Red", 345, 15),
    ("Orange", 15, 45),
    ("Yellow", 45, 70),
    ("Green", 70, 160),
    ("Cyan", 160, 200),
    ("Blue", 200, 260),
    ("Purple / pink", 260, 345),
]
MIN_SATURATION = 0.25              # a pixel counts as "colorful" above this ...
MIN_VALUE, MAX_VALUE = 0.15, 0.95  # ... and when it is not near-black / near-white
MIN_COLORFUL_SHARE = 0.15          # photos with fewer colorful pixels are "Neutral"


def hue_bin(h_deg):
    idx = np.zeros(h_deg.shape, dtype=int)
    for i, (_, lo, hi) in enumerate(HUE_BINS):
        inside = ((h_deg >= lo) | (h_deg < hi)) if lo > hi else ((h_deg >= lo) & (h_deg < hi))
        idx[inside] = i
    return idx


def measure(data: bytes) -> dict:
    """Dominant color bin + summary color stats for one photo."""
    img = Image.open(io.BytesIO(data))
    img.draft("RGB", (128, 128))  # fast JPEG decode at reduced size
    img = img.convert("RGB")
    img.thumbnail((96, 96))
    hsv = np.asarray(img.convert("HSV"), dtype=float) / 255.0
    h, s, v = (hsv[..., k].ravel() for k in range(3))
    colorful = (s > MIN_SATURATION) & (v > MIN_VALUE) & (v < MAX_VALUE)
    out = {
        "brightness": v.mean(),
        "saturation": s.mean(),
        "colorful_share": colorful.mean(),
    }
    if out["colorful_share"] < MIN_COLORFUL_SHARE:
        out.update(color="Neutral", hue=np.nan, color_strength=0.0)
        return out
    h_deg, w = h[colorful] * 360, s[colorful]
    counts = np.bincount(hue_bin(h_deg), weights=w, minlength=len(HUE_BINS))
    rad = np.radians(h_deg)
    mean_hue = np.degrees(np.arctan2((np.sin(rad) * w).sum(), (np.cos(rad) * w).sum())) % 360
    out.update(
        color=HUE_BINS[int(counts.argmax())][0],
        hue=mean_hue,
        # how much of the photo is the winning color (used to pick clear examples)
        color_strength=counts.max() / len(h),
    )
    return out


def measure_part(path: Path) -> list:
    rows = []
    with tarfile.open(path) as tar:
        for m in tar:
            if not m.isfile():
                continue
            try:
                row = measure(tar.extractfile(m).read())
            except Exception:  # unreadable / corrupt image
                continue
            row["photo_id"] = Path(m.name).stem
            row["part"] = path.name
            rows.append(row)
    print(f"  {path.name}: {len(rows):,} photos")
    return rows


def save_examples(colors: pd.DataFrame):
    """Save small example photos for each color and brightness group."""
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    for old in EXAMPLES.glob("*.jpg"):
        old.unlink()
    picks = []
    for color, grp in colors.groupby("color"):
        strong = grp.sort_values("color_strength", ascending=False).head(400)
        if color == "Neutral":
            strong = grp
        selected = strong.sample(min(EXAMPLES_PER_GROUP, len(strong)), random_state=839).copy()
        selected["example_kind"] = "color"
        selected["example_group"] = color
        picks.append(selected)

    brightness = colors.copy()
    brightness["brightness_group"] = pd.qcut(
        brightness.brightness.round(4), 5, labels=BRIGHTNESS_GROUPS
    ).astype(str)
    for group, grp in brightness.groupby("brightness_group", observed=True):
        selected = grp.sample(min(EXAMPLES_PER_GROUP, len(grp)), random_state=839).copy()
        selected["example_kind"] = "brightness"
        selected["example_group"] = group
        picks.append(selected)

    picks = pd.concat(picks)
    for part, grp in picks.groupby("part"):
        with tarfile.open(PHOTOS / part) as tar:
            for r in grp.itertuples():
                img = Image.open(tar.extractfile(f"photos/{r.photo_id}.jpg")).convert("RGB")
                img.thumbnail((240, 240))
                slug = r.example_group.lower().replace(" / ", "_").replace(" ", "_")
                prefix = "brightness_" if r.example_kind == "brightness" else ""
                img.save(EXAMPLES / f"{prefix}{slug}__{r.photo_id}.jpg", quality=80)
    print(f"Saved {len(picks)} color and brightness example photos to {EXAMPLES}")


def business_lookup():
    from prep_data import assign_metro, load_businesses

    b = load_businesses()
    b["is_restaurant"] = b.categories.fillna("").str.contains(r"\bRestaurants\b")
    b = assign_metro(b)
    return b[["business_id", "name", "stars", "review_count", "metro", "is_restaurant"]]


def main():
    parts = sorted(PHOTOS.glob("photos.part_*.tar"))
    if not parts:
        raise SystemExit(f"No photos.part_*.tar files in {PHOTOS} -- run split_photos.py first.")
    print(f"Measuring photos in {len(parts)} parts ...")
    with ProcessPoolExecutor() as pool:
        rows = [r for part_rows in pool.map(measure_part, parts) for r in part_rows]
    colors = pd.DataFrame(rows)

    meta = pd.read_json(PHOTOS / "photos.json", lines=True)[["photo_id", "business_id", "label"]]
    colors = colors.merge(meta, on="photo_id").merge(business_lookup(), on="business_id")
    OUT.mkdir(exist_ok=True)
    save_examples(colors)
    keep = ["photo_id", "business_id", "name", "label", "color", "hue", "brightness",
            "saturation", "colorful_share", "stars", "review_count", "metro", "is_restaurant"]
    colors[keep].round(4).to_csv(OUT / "photo_colors.csv", index=False)
    print(f"Wrote {len(colors):,} rows to {OUT / 'photo_colors.csv'}")
    print(colors.groupby("color").stars.describe().round(2))


if __name__ == "__main__":
    main()
