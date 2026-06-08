"""Step: inject print-quality typography rules into an EPUB's CSS.

Adds:
- Paragraph indentation (text-indent), justified text, controlled line-height.
- No indent for the first paragraph after headings or images.
- Heading margins and `page-break-after: avoid` so a heading is not orphaned
  at the bottom of a page.

By default the rules use ``!important`` so reader apps (Apple Books, Calibre)
that ship aggressive default stylesheets do not override them. Use
``--no-important`` for a soft version that respects reader preferences.

Usage:
    python -m epub_translator.steps.typography --epub book.epub
    python -m epub_translator.steps.typography --epub book.epub --no-important
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from epub_translator.epub_utils import find_css, open_epub, repack_epub


def _rules(important: bool) -> str:
    suffix = " !important" if important else ""
    return f"""
/* print typography rules (epub-translator) */
p {{
  text-indent: 1.5em{suffix};
  margin: 0 0 0.25em 0{suffix};
  text-align: justify{suffix};
  line-height: 1.4{suffix};
}}
body > p:first-of-type,
div > p:first-of-type,
img + p,
h1 + p, h2 + p, h3 + p, h4 + p, h5 + p, h6 + p {{
  text-indent: 0{suffix};
}}
h1, h2, h3, h4, h5, h6 {{
  margin-top: 1.2em{suffix};
  margin-bottom: 0.6em{suffix};
  page-break-after: avoid;
}}
"""


def apply_typography(epub_path: Path, important: bool) -> None:
    with open_epub(epub_path, prefix="epub_typo_") as work:
        css_path = find_css(work)
        if css_path is None:
            print("WARN: no CSS file found in EPUB; nothing to update.")
            return

        css = css_path.read_text(encoding="utf-8")
        # Remove any previous block we inserted (idempotent).
        css = re.sub(
            r"\n/\* print typography rules.*?(?=\n[^/\s]|\Z)",
            "",
            css,
            flags=re.S,
        )
        css = css.rstrip() + _rules(important)
        css_path.write_text(css, encoding="utf-8")
        print(
            f"CSS updated: {css_path.name} "
            f"({'with !important' if important else 'soft'})"
        )

        repack_epub(work, epub_path)

    print(f"Done. Size: {epub_path.stat().st_size / 1024 / 1024:.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inject print typography CSS rules into an EPUB."
    )
    parser.add_argument("--epub", required=True, type=Path, help="Path to EPUB")
    parser.add_argument(
        "--no-important",
        action="store_true",
        help="Generate soft rules without !important",
    )
    args = parser.parse_args()

    if not args.epub.exists():
        print(f"ERROR: file not found: {args.epub}", file=sys.stderr)
        sys.exit(1)

    apply_typography(args.epub, important=not args.no_important)


if __name__ == "__main__":
    main()
