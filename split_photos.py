"""Split Yelp's photo download into GitHub-sized tar files (default 90 MB each),
in RANDOM order, so any subset of parts is a representative random sample.

How it works: pass 1 lists every photo in the zip; the photos are shuffled with a
fixed seed and packed into parts; pass 2 writes them. Because the order is random,
photos.part_000.tar alone is a random ~2,500-photo sample, parts 000-007 together are
a random ~20,000-photo sample, and so on. Push as many parts as you want.

Usage (from the repo folder):
    python split_photos.py ~/Downloads/Yelp-Photos.zip                  # all photos, shuffled
    python split_photos.py ~/Downloads/Yelp-Photos.zip --sample 20000   # only a random 20k
Options: --part-mb 90  --seed 839  --out dataset/yelp_photos

Output (in --out, default dataset/yelp_photos/):
    photos.json            photo_id, business_id, caption, label for EVERY photo
    photo_parts.csv        photo_id -> which part it is in (only the photos written)
    photos.part_000.tar    photos/<photo_id>.jpg ...
    photos.part_001.tar    ...
Other small files in the download (PDF, txt) are copied next to them.

Works whether the zip holds the photos directly or holds a yelp_photos.tar inside it.
Takes a few minutes on the full 7.5 GB download (it reads the zip twice).
"""
import argparse
import csv
import io
import random
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

BLOCK = 512
TAR_OVERHEAD = 2 * BLOCK + 20 * BLOCK  # end-of-archive marker + final record padding
PHOTO_EXT = (".jpg", ".jpeg", ".png")


def padded(n: int) -> int:
    return -(-n // BLOCK) * BLOCK


def entry_cost(size: int) -> int:
    """Bytes one file takes inside a tar (header + data padded to 512)."""
    return BLOCK + padded(size)


def iter_entries(zip_path: Path, read_data: bool):
    """Yield (name, size, fileobj-or-None) for every file in the download, looking
    inside any .tar / .tar.gz nested in the zip. Also accepts a (gzipped) tar that
    was given a .zip name."""
    if not zipfile.is_zipfile(zip_path):
        with tarfile.open(zip_path, mode="r|*") as tar:
            for m in tar:
                if m.isfile():
                    yield m.name, m.size, (tar.extractfile(m) if read_data else None)
        return
    with zipfile.ZipFile(zip_path) as zf:
        for zi in zf.infolist():
            if zi.is_dir() or "__MACOSX" in zi.filename:
                continue
            lower = zi.filename.lower()
            if lower.endswith((".tar", ".tar.gz", ".tgz")):
                # "r|*" auto-detects compression: Yelp's ".tar" files are really gzipped
                with zf.open(zi) as raw, tarfile.open(fileobj=raw, mode="r|*") as tar:
                    for m in tar:
                        if m.isfile():
                            yield m.name, m.size, (tar.extractfile(m) if read_data else None)
            elif read_data:
                with zf.open(zi) as f:
                    yield zi.filename, zi.file_size, f
            else:
                yield zi.filename, zi.file_size, None


def is_photo(name: str) -> bool:
    base = Path(name).name
    return not base.startswith("._") and base.lower().endswith(PHOTO_EXT)


def plan_parts(photos: dict, limit: int, sample: int, seed: int) -> dict:
    """Shuffle photos and pack them, in shuffled order, into parts of <= limit bytes.
    Returns {photo basename: part index}."""
    names = sorted(photos)
    rng = random.Random(seed)
    rng.shuffle(names)
    if sample:
        names = names[:sample]
    plan, part, used = {}, 0, TAR_OVERHEAD
    for n in names:
        cost = entry_cost(photos[n])
        if cost + TAR_OVERHEAD > limit:
            print(f"  skipping {n}: bigger than one part", file=sys.stderr)
            continue
        if used + cost > limit:
            part, used = part + 1, TAR_OVERHEAD
        plan[n] = part
        used += cost
    return plan


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zip", type=Path, help="path to Yelp-Photos.zip")
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "dataset" / "yelp_photos")
    ap.add_argument("--part-mb", type=float, default=90, help="max size of each part in MB (default 90)")
    ap.add_argument("--sample", type=int, default=0, help="only write this many random photos (0 = all)")
    ap.add_argument("--seed", type=int, default=839, help="random seed (same seed = same sample)")
    args = ap.parse_args()

    if not args.zip.exists():
        sys.exit(f"Not found: {args.zip}")
    args.out.mkdir(parents=True, exist_ok=True)
    if list(args.out.glob("photos.part_*.tar")):
        sys.exit(f"{args.out} already has photos.part_*.tar files -- delete them first.")
    limit = int(args.part_mb * 2**20)

    # ---- pass 1: list photos and their sizes
    print(f"Pass 1/2: listing photos in {args.zip.name} ...")
    photos = {}
    for name, size, _ in iter_entries(args.zip, read_data=False):
        if is_photo(name):
            photos[Path(name).name] = size
            if len(photos) % 25000 == 0:
                print(f"  {len(photos):,} photos found")
    if not photos:
        sys.exit("No photos found in the zip.")
    plan = plan_parts(photos, limit, args.sample, args.seed)
    n_parts = max(plan.values()) + 1
    print(f"  {len(photos):,} photos found; writing {len(plan):,} in random order "
          f"to {n_parts} parts (seed {args.seed})")

    # ---- pass 2: write every planned photo straight into its part
    print("Pass 2/2: writing parts ...")
    tars = [
        tarfile.open(args.out / f"photos.part_{i:03d}.tar", "w", format=tarfile.GNU_FORMAT)
        for i in range(n_parts)
    ]
    counts = [0] * n_parts
    written = 0
    try:
        for name, size, f in iter_entries(args.zip, read_data=True):
            base = Path(name).name
            if is_photo(name):
                part = plan.get(base)
                if part is None:
                    continue
                info = tarfile.TarInfo(f"photos/{base}")
                info.size = size
                tars[part].addfile(info, f)
                counts[part] += 1
                written += 1
                if written % 25000 == 0:
                    print(f"  {written:,} / {len(plan):,}")
            elif not base.startswith("._"):
                # photos.json, PDF, txt: copy as-is
                dest = args.out / base
                with open(dest, "wb") as out:
                    shutil.copyfileobj(f, out)
                mb = dest.stat().st_size / 2**20
                flag = "  <-- over GitHub's 100 MB limit!" if mb > 100 else ""
                print(f"  copied {base} ({mb:.1f} MB){flag}")
    finally:
        for t in tars:
            t.close()

    with open(args.out / "photo_parts.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["photo_id", "part"])
        for base, part in sorted(plan.items(), key=lambda kv: (kv[1], kv[0])):
            w.writerow([Path(base).stem, part])

    total = 0
    for i in range(n_parts):
        size = (args.out / f"photos.part_{i:03d}.tar").stat().st_size
        total += size
        print(f"  photos.part_{i:03d}.tar: {counts[i]:,} photos, {size / 2**20:.1f} MB")
    print(f"\nDone: {written:,} photos in {n_parts} parts, {total / 2**30:.2f} GB, in {args.out}")
    print(f"Every part is a random mix: the first k parts are a random sample of about "
          f"{written // n_parts:,} x k photos.")
    if total > 1.5 * 2**30:
        print("Tip: GitHub rejects a single push over ~2 GB -- push the parts in batches of ~15.")


if __name__ == "__main__":
    main()
