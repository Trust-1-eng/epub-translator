"""Step: strip both covers from an EPUB to produce a "block-only" version.

Print shops print the book block (interior pages) and the cover separately —
the cover goes on thick, possibly laminated stock; the block on regular paper.
If your block EPUB still contains cover pages, they end up printed on the wrong
paper. This step removes ``titlepage.xhtml`` and ``backcover.xhtml`` along with
their OPF declarations.

Usage:
    python -m epub_translator.steps.block_only --epub book.epub --output block.epub
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from epub_translator.epub_utils import find_opf, open_epub, repack_epub


def make_block_only(src: Path, dst: Path) -> None:
    with open_epub(src, prefix="epub_block_") as work:
        for name in ("titlepage.xhtml", "backcover.xhtml"):
            for found in work.rglob(name):
                found.unlink()
                print(f"Removed {found.relative_to(work)}")

        opf_path = find_opf(work)
        opf = opf_path.read_text(encoding="utf-8")

        for href in ("titlepage.xhtml", "Text/backcover.xhtml", "backcover.xhtml"):
            opf = re.sub(
                rf'\s*<item[^/]*href="[^"]*{re.escape(href)}"[^/]*/>',
                "",
                opf,
            )
        for idref in ("titlepage.xhtml", "backcover", "cover"):
            opf = re.sub(
                rf'\s*<itemref[^/]*idref="{re.escape(idref)}"[^/]*/>',
                "",
                opf,
            )
        opf = re.sub(r'\s*<reference[^/]*type="title-page"[^/]*/>', "", opf)
        opf = re.sub(r'\s*<reference[^/]*type="cover"[^/]*/>', "", opf)
        opf = re.sub(r'\s*<meta[^/]*name="cover"[^/]*/>', "", opf)

        opf_path.write_text(opf, encoding="utf-8")
        print("OPF cleaned of cover references")

        repack_epub(work, dst)

    print(f"\nBlock-only EPUB: {dst}")
    print(f"Size: {dst.stat().st_size / 1024 / 1024:.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Strip both covers from EPUB for separate-cover printing."
    )
    parser.add_argument("--epub", required=True, type=Path, help="Source EPUB")
    parser.add_argument(
        "--output", required=True, type=Path, help="Output block-only EPUB"
    )
    args = parser.parse_args()

    if not args.epub.exists():
        print(f"ERROR: file not found: {args.epub}", file=sys.stderr)
        sys.exit(1)

    make_block_only(args.epub, args.output)


if __name__ == "__main__":
    main()
