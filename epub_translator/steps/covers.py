"""Step: manage EPUB front and back covers.

Three subcommands:

* ``add-front``  Create or replace the front cover. Works for EPUBs that have
                 no embedded cover (e.g. many Project Gutenberg books).
* ``add-back``   Append a back cover page as the last spine entry.
* ``replace``    Swap the PNG files of existing covers without touching the
                 EPUB structure (useful when iterating on cover artwork).

Usage:
    python -m epub_translator.steps.covers add-front  --epub book.epub --image front.png
    python -m epub_translator.steps.covers add-back   --epub book.epub --image back.png
    python -m epub_translator.steps.covers replace    --epub book.epub \\
        [--front front.png] [--back back.png]
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

from epub_translator.epub_utils import find_opf, open_epub, repack_epub


TITLEPAGE_XHTML = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
<title>Cover</title>
<style type="text/css">
body {{ margin: 0; padding: 0; text-align: center; }}
img {{ max-width: 100%; max-height: 100vh; }}
</style>
</head>
<body>
<p><img src="../Images/{filename}" alt="Cover"/></p>
</body>
</html>
"""

BACKCOVER_XHTML = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
<title>Back Cover</title>
<style type="text/css">
body { margin: 0; padding: 0; text-align: center; }
img { max-width: 100%; max-height: 100vh; }
</style>
</head>
<body>
<p><img src="../Images/backcover.png" alt="Back cover"/></p>
</body>
</html>
"""


# ──────────────────────────────────────────────────────────────────────────
# Detection helpers
# ──────────────────────────────────────────────────────────────────────────

# Common front-cover image filenames used by EPUB packagers.
_FRONT_COVER_CANDIDATES = (
    "main-1.png",
    "cover.png",
    "cover.jpg",
    "cover.jpeg",
    "image_001.png",
    "image1.png",
)


def _find_front_cover_image(extract_dir: Path) -> Path | None:
    """Locate the existing front-cover image in an EPUB tree, if any."""
    # 1. Look for OPF declaration <meta name="cover" content="cover-id"/> →
    #    then resolve cover-id to a manifest item.
    opf = find_opf(extract_dir)
    opf_text = opf.read_text(encoding="utf-8")
    meta = re.search(r'<meta\s+name="cover"\s+content="([^"]+)"', opf_text)
    if meta:
        cover_id = meta.group(1)
        item = re.search(
            rf'<item[^>]+id="{re.escape(cover_id)}"[^>]+href="([^"]+)"[^/]*/>',
            opf_text,
        )
        if item:
            return opf.parent / item.group(1)

    # 2. Fall back to common filenames.
    for name in _FRONT_COVER_CANDIDATES:
        candidate = next(extract_dir.rglob(name), None)
        if candidate is not None:
            return candidate
    return None


# ──────────────────────────────────────────────────────────────────────────
# add-front
# ──────────────────────────────────────────────────────────────────────────


def add_front(epub_path: Path, image_path: Path) -> None:
    """Add a front cover to an EPUB that doesn't have one (or replace existing)."""
    with open_epub(epub_path, prefix="epub_front_") as work:
        opf_path = find_opf(work)
        opf_dir = opf_path.parent

        images_dir = opf_dir / "Images"
        images_dir.mkdir(exist_ok=True)
        front_filename = "cover.png"
        front_dest = images_dir / front_filename
        shutil.copy(image_path, front_dest)
        print(f"Image copied: {front_dest.relative_to(work)}")

        text_dir = opf_dir / "Text"
        text_dir.mkdir(exist_ok=True)
        title_xhtml = text_dir / "titlepage.xhtml"
        title_xhtml.write_text(
            TITLEPAGE_XHTML.format(filename=front_filename), encoding="utf-8"
        )
        print(f"Page created: {title_xhtml.relative_to(work)}")

        opf = opf_path.read_text(encoding="utf-8")

        # manifest: image + xhtml
        if 'id="cover-img"' not in opf:
            new_img = (
                f'<item id="cover-img" href="Images/{front_filename}" '
                f'media-type="image/png"/>'
            )
            new_xhtml = (
                '<item id="titlepage" href="Text/titlepage.xhtml" '
                'media-type="application/xhtml+xml"/>'
            )
            opf = re.sub(
                r"(</manifest>)",
                f"  {new_img}\n  {new_xhtml}\n\\1",
                opf,
                count=1,
            )
            print("Manifest updated (cover-img + titlepage)")

        # <meta name="cover" content="cover-img"/>
        if '<meta name="cover"' not in opf:
            opf = re.sub(
                r"(</metadata>)",
                '  <meta name="cover" content="cover-img"/>\n\\1',
                opf,
                count=1,
            )
            print("Metadata updated (<meta name=\"cover\">)")

        # spine: titlepage first
        if 'idref="titlepage"' not in opf:
            opf = re.sub(
                r"(<spine[^>]*>)",
                '\\1\n    <itemref idref="titlepage" linear="yes"/>',
                opf,
                count=1,
            )
            print("Spine updated (titlepage first)")

        opf_path.write_text(opf, encoding="utf-8")
        repack_epub(work, epub_path)

    print(f"\nDone: {epub_path}")


# ──────────────────────────────────────────────────────────────────────────
# add-back
# ──────────────────────────────────────────────────────────────────────────


def add_back(epub_path: Path, image_path: Path) -> None:
    """Append a back cover page as the last spine entry."""
    with open_epub(epub_path, prefix="epub_back_") as work:
        opf_path = find_opf(work)
        opf_dir = opf_path.parent

        images_dir = opf_dir / "Images"
        images_dir.mkdir(exist_ok=True)
        shutil.copy(image_path, images_dir / "backcover.png")
        print(f"Image copied: Images/backcover.png")

        text_dir = opf_dir / "Text"
        text_dir.mkdir(exist_ok=True)
        back_xhtml = text_dir / "backcover.xhtml"
        back_xhtml.write_text(BACKCOVER_XHTML, encoding="utf-8")
        print(f"Page created: Text/backcover.xhtml")

        opf = opf_path.read_text(encoding="utf-8")

        if 'id="backcover-img"' not in opf:
            new_img = (
                '<item id="backcover-img" href="Images/backcover.png" '
                'media-type="image/png"/>'
            )
            new_xhtml = (
                '<item id="backcover" href="Text/backcover.xhtml" '
                'media-type="application/xhtml+xml"/>'
            )
            opf = re.sub(
                r"(</manifest>)",
                f"  {new_img}\n  {new_xhtml}\n\\1",
                opf,
                count=1,
            )
            print("Manifest updated")

        if 'idref="backcover"' not in opf:
            opf = re.sub(
                r"(</spine>)",
                '  <itemref idref="backcover"/>\n\\1',
                opf,
                count=1,
            )
            print("Spine updated")

        opf_path.write_text(opf, encoding="utf-8")
        repack_epub(work, epub_path)

    print(f"\nDone: {epub_path}")


# ──────────────────────────────────────────────────────────────────────────
# replace
# ──────────────────────────────────────────────────────────────────────────


def replace_covers(
    epub_path: Path, front: Path | None, back: Path | None
) -> None:
    """Replace existing cover image files without touching XHTML or OPF."""
    if not front and not back:
        print("ERROR: at least one of --front or --back is required.", file=sys.stderr)
        sys.exit(1)

    with open_epub(epub_path, prefix="epub_swap_") as work:
        if front:
            target = _find_front_cover_image(work)
            if target is None:
                print(
                    "ERROR: no front cover image found. Use 'add-front' instead.",
                    file=sys.stderr,
                )
                sys.exit(1)
            shutil.copy(front, target)
            print(f"Front cover updated: {target.relative_to(work)}")

        if back:
            target = next(work.rglob("backcover.png"), None)
            if target is None:
                print(
                    "ERROR: backcover.png not found. Use 'add-back' instead.",
                    file=sys.stderr,
                )
                sys.exit(1)
            shutil.copy(back, target)
            print(f"Back cover updated: {target.relative_to(work)}")

        repack_epub(work, epub_path)

    print(f"\nDone: {epub_path}")


# ──────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Manage EPUB covers (add-front, add-back, replace)."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_front = sub.add_parser("add-front", help="Add or replace the front cover")
    p_front.add_argument("--epub", required=True, type=Path)
    p_front.add_argument("--image", required=True, type=Path)

    p_back = sub.add_parser("add-back", help="Add the back cover")
    p_back.add_argument("--epub", required=True, type=Path)
    p_back.add_argument("--image", required=True, type=Path)

    p_repl = sub.add_parser("replace", help="Replace cover image files only")
    p_repl.add_argument("--epub", required=True, type=Path)
    p_repl.add_argument("--front", type=Path, help="New front cover image")
    p_repl.add_argument("--back", type=Path, help="New back cover image")

    args = parser.parse_args()

    if not args.epub.exists():
        print(f"ERROR: file not found: {args.epub}", file=sys.stderr)
        sys.exit(1)

    if args.cmd == "add-front":
        if not args.image.exists():
            print(f"ERROR: image not found: {args.image}", file=sys.stderr)
            sys.exit(1)
        add_front(args.epub, args.image)
    elif args.cmd == "add-back":
        if not args.image.exists():
            print(f"ERROR: image not found: {args.image}", file=sys.stderr)
            sys.exit(1)
        add_back(args.epub, args.image)
    elif args.cmd == "replace":
        for path in (args.front, args.back):
            if path is not None and not path.exists():
                print(f"ERROR: image not found: {path}", file=sys.stderr)
                sys.exit(1)
        replace_covers(args.epub, args.front, args.back)


if __name__ == "__main__":
    main()
