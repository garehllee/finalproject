"""Build the web fonts the app serves from the PP Mori OTF source files in type/.

Web-font best practices applied here:
  * WOFF2 (Brotli-compressed): the smallest format every current browser supports.
  * Only the weights the type scale uses (see DESIGN_NOTES.md, "Typography"):
        Regular 400, Regular Italic 400, SemiBold 600, ExtraBold 800.
    Book (300) and ExtraLight (100) stay in type/ as source files but are not shipped:
    every extra weight is another download, and thin weights read poorly at text sizes.
  * Subset to the Latin character set (the same range Google Fonts calls "latin") while
    keeping the default OpenType features (kerning, ligatures, fractions...).
    .streamlit/config.toml declares the same range as unicodeRange, so any character
    outside it falls back to the system font instead of showing a missing-glyph box.

Run:  python prep_fonts.py      (needs:  pip install fonttools brotli)
Output: static/fonts/PPMori-*.woff2
"""
from pathlib import Path

from fontTools import subset

ROOT = Path(__file__).parent
SRC, OUT = ROOT / "type", ROOT / "static" / "fonts"

FILES = ["PPMori-Regular", "PPMori-RegularItalic", "PPMori-SemiBold", "PPMori-ExtraBold"]

# Google Fonts' "latin" subset. Keep in sync with unicodeRange in .streamlit/config.toml.
LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,"
         "U+0329,U+2000-206F,U+20AC,U+2122,U+2190-2199,U+2212,U+2215,U+2248,U+2260,U+2264-2265")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["*"]  # keep all OpenType features
        opts.name_IDs = ["*"]
        opts.notdef_outline = True
        font = subset.load_font(SRC / f"{name}.otf", opts)
        s = subset.Subsetter(opts)
        s.populate(unicodes=subset.parse_unicodes(LATIN))
        s.subset(font)
        out = OUT / f"{name}.woff2"
        subset.save_font(font, out, opts)
        print(f"{name}: {(SRC / f'{name}.otf').stat().st_size / 1024:.0f} KB otf -> "
              f"{out.stat().st_size / 1024:.0f} KB woff2")


if __name__ == "__main__":
    main()
