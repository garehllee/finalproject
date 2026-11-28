"""Split Yelp's photo download into GitHub-sized tar files (default 90 MB each).

Each output part is a complete, valid .tar holding whole photos, so any part can be
opened on its own -- you can push all of them, or just the first few as a sample.

Usage (from the repo folder):
    python split_photos.py ~/Downloads/Yelp-Photos.zip
    python split_photos.py ~/Downloads/Yelp-Photos.zip --max-photos 20000   # sample only
    python split_photos.py ~/Downloads/Yelp-Photos.zip --part-mb 90 --out dataset/yelp_photos

Output (in --out, default dataset/yelp_photos/):
    photos.json                 photo_id, business_id, caption, label for every photo
    photos.part_000.tar         photos/<photo_id>.jpg ...
    photos.part_001.tar         ...
Other small files in the download (PDF, txt) are copied next to them.

Works whether the zip holds the photos directly or holds a yelp_photos.tar inside it.
Nothing is extracted to disk except the output parts.
"""
import argparse
import io
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

BLOCK = 512
TAR_END = 2 * BLOCK          # end-of-archive marker
TAR_RECORD = 20 * BLOCK      # tar pads the file out to a multiple of this


def padded(n: int) -> int:
    return -(-n // BLOCK) * BLOCK


class PartWriter:
    """Writes photos into photos.part_NNN.tar files, never exceeding limit bytes."""

    def __init__(self, out: Path, limit: int):
        self.out, self.limit = out, limit
        self.index, self.tar, self.count, self.total_photos = -1, None, 0, 0
        self.sizes = []

    def _open_next(self):
        self.close()
        self.index += 1
        self.path = self.out / f"photos.part_{self.index:03d}.tar"
        self.tar = tarfile.open(self.path, "w", format=tarfile.GNU_FORMAT)
        self.count = 0

    def add(self, name: str, data: bytes):
        need = BLOCK + padded(len(data)) + TAR_END + TAR_RECORD
        if need > self.limit:
            print(f"  skipping {name}: bigger than one part", file=sys.stderr)
            return
        if self.tar is None or self.tar.offset + need > self.limit:
            self._open_next()
        info = tarfile.TarInfo(name)
        info.size = len(data)
        self.tar.addfile(info, io.BytesIO(data))
        self.count += 1
        self.total_photos += 1

    def close(self):
        if self.tar is not None:
            self.tar.close()
            size = self.path.stat().st_size
            self.sizes.append(size)
            print(f"  {self.path.name}: {self.count:,} photos, {size / 2**20:.1f} MB")
            self.tar = None


def iter_entries(zip_path: Path):
    """Yield (name, file object) for every file in the download, looking inside
    any .tar / .tar.gz nested in the zip."""
    with zipfile.ZipFile(zip_path) as zf:
        for zi in zf.infolist():
            if zi.is_dir() or "__MACOSX" in zi.filename:
                continue
            lower = zi.filename.lower()
            if lower.endswith((".tar", ".tar.gz", ".tgz")):
                mode = "r|" if lower.endswith(".tar") else "r|gz"
                with zf.open(zi) as raw, tarfile.open(fileobj=raw, mode=mode) as tar:
                    for m in tar:
                        if m.isfile():
                            yield m.name, tar.extractfile(m)
            else:
                with zf.open(zi) as f:
                    yield zi.filename, f


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zip", type=Path, help="path to Yelp-Photos.zip")
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "dataset" / "yelp_photos")
    ap.add_argument("--part-mb", type=float, default=90, help="max size of each part in MB (default 90)")
    ap.add_argument("--max-photos", type=int, default=0, help="stop after this many photos (0 = all)")
    args = ap.parse_args()

    if not args.zip.exists():
        sys.exit(f"Not found: {args.zip}")
    args.out.mkdir(parents=True, exist_ok=True)
    if list(args.out.glob("photos.part_*.tar")):
        sys.exit(f"{args.out} already has photos.part_*.tar files -- delete them first.")

    limit = int(args.part_mb * 2**20)
    writer = PartWriter(args.out, limit)
    print(f"Reading {args.zip.name} ...")
    for name, f in iter_entries(args.zip):
        base = Path(name).name
        if base.startswith("._"):
            continue  # macOS resource-fork junk
        if base.lower().endswith((".jpg", ".jpeg", ".png")):
            if args.max_photos and writer.total_photos >= args.max_photos:
                continue
            writer.add(f"photos/{base}", f.read())
        else:
            # photos.json, PDF, txt: copy as-is (warn if too big for GitHub)
            dest = args.out / base
            with open(dest, "wb") as out:
                shutil.copyfileobj(f, out)
            size = dest.stat().st_size
            flag = "  <-- over GitHub's 100 MB limit!" if size > 100 * 2**20 else ""
            print(f"  copied {base} ({size / 2**20:.1f} MB){flag}")
    writer.close()

    total = sum(writer.sizes)
    print(f"\nDone: {writer.total_photos:,} photos in {len(writer.sizes)} parts, "
          f"{total / 2**30:.2f} GB total, in {args.out}")
    if total > 1.5 * 2**30:
        print("Tip: GitHub rejects a single push over ~2 GB -- commit and push the parts in batches "
              "(e.g. 15 parts at a time).")


if __name__ == "__main__":
    main()
