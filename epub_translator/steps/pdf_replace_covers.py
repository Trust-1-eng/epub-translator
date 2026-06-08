"""Step: replace the first and last pages of a PDF with full-bleed cover images.

When Calibre (or any other tool) converts an EPUB to PDF, the cover pages end up
with white margins and possibly page numbers because they are rendered through
HTML/CSS. Most print shops require borderless covers. This step generates
single-page PDFs from PNG images and uses them to replace page 1 and page N
of the target PDF.

Usage:
    python -m epub_translator.steps.pdf_replace_covers \\
        --pdf book.pdf --front front.png --back back.png \\
        --width-mm 148 --height-mm 210
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from epub_translator.pdf_utils import replace_first_last_pages


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Replace PDF first/last pages with full-bleed cover images."
    )
    parser.add_argument("--pdf", required=True, type=Path, help="Target PDF")
    parser.add_argument("--front", required=True, type=Path, help="Front cover PNG")
    parser.add_argument("--back", required=True, type=Path, help="Back cover PNG")
    parser.add_argument(
        "--width-mm",
        required=True,
        type=float,
        help="Page width in mm (e.g. 148 for A5, 170 for printto B5)",
    )
    parser.add_argument(
        "--height-mm",
        required=True,
        type=float,
        help="Page height in mm (e.g. 210 for A5, 240 for printto B5)",
    )
    args = parser.parse_args()

    for p in (args.pdf, args.front, args.back):
        if not p.exists():
            print(f"ERROR: file not found: {p}", file=sys.stderr)
            sys.exit(1)

    replace_first_last_pages(
        args.pdf, args.front, args.back, args.width_mm, args.height_mm
    )
    print(
        f"Done: {args.pdf} ({args.pdf.stat().st_size / 1024 / 1024:.1f} MB), "
        f"covers replaced ({args.width_mm:.0f}x{args.height_mm:.0f} mm full-bleed)"
    )


if __name__ == "__main__":
    main()
