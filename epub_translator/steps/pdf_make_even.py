"""Step: ensure a PDF has an even number of pages by appending a blank if odd.

Print shops require an even page count because each printed sheet carries two
pages (front + back). An odd count produces a dangling sheet at the end.

Usage:
    python -m epub_translator.steps.pdf_make_even --pdf book.pdf [--pdf other.pdf ...]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from epub_translator.pdf_utils import ensure_even_pages


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Append a blank page if PDF page count is odd."
    )
    parser.add_argument(
        "--pdf",
        action="append",
        required=True,
        type=Path,
        help="PDF file(s) to fix. Repeat for multiple files.",
    )
    args = parser.parse_args()

    for path in args.pdf:
        if not path.exists():
            print(f"ERROR: file not found: {path}", file=sys.stderr)
            sys.exit(1)

    for path in args.pdf:
        added = ensure_even_pages(path)
        if added:
            print(f"{path}: blank page appended")
        else:
            print(f"{path}: already even")


if __name__ == "__main__":
    main()
