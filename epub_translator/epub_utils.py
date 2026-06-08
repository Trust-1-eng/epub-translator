"""Shared EPUB helpers — extract, repack, locate key files.

EPUB is a zip file with a strict layout requirement: the ``mimetype`` entry
must be the first member, stored without compression. ``repack_epub`` enforces
this so all step scripts produce reader-compatible files.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


# Files we should never include when repacking (OS / IDE garbage).
_IGNORED_NAMES = {".DS_Store", "Thumbs.db"}


def extract_epub(epub_path: Path, dest_dir: Path) -> None:
    """Extract ``epub_path`` into ``dest_dir`` (which is created if missing)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(epub_path, "r") as z:
        z.extractall(dest_dir)


def repack_epub(src_dir: Path, output_path: Path) -> None:
    """Pack ``src_dir`` into ``output_path`` as a spec-compliant EPUB.

    Overwrites ``output_path`` if it exists. The ``mimetype`` member is written
    first with ``ZIP_STORED`` per the EPUB spec; everything else is deflated.
    """
    if output_path.exists():
        output_path.unlink()

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as z:
        mimetype = src_dir / "mimetype"
        if mimetype.exists():
            z.write(mimetype, "mimetype", compress_type=zipfile.ZIP_STORED)
        for root, _, files in os.walk(src_dir):
            for name in files:
                if name in _IGNORED_NAMES:
                    continue
                full = Path(root) / name
                rel = full.relative_to(src_dir)
                if str(rel) == "mimetype":
                    continue
                z.write(full, str(rel))


@contextmanager
def open_epub(epub_path: Path, prefix: str = "epub_") -> Iterator[Path]:
    """Context manager: extract EPUB to a temp dir, yield the path, then clean up.

    Usage:
        with open_epub(book_path) as work:
            opf = find_opf(work)
            ...  # mutate files under ``work``
            repack_epub(work, book_path)
    """
    work = Path(tempfile.mkdtemp(prefix=prefix))
    try:
        extract_epub(epub_path, work)
        yield work
    finally:
        shutil.rmtree(work, ignore_errors=True)


def find_opf(extract_dir: Path) -> Path:
    """Return the path to the OPF file in an extracted EPUB tree."""
    opf = next(extract_dir.rglob("*.opf"), None)
    if opf is None:
        raise FileNotFoundError(f"OPF not found under {extract_dir}")
    return opf


def find_content_files(extract_dir: Path) -> list[Path]:
    """Return all XHTML/HTML content files in the EPUB tree, sorted."""
    suffixes = (".xhtml", ".html", ".htm")
    files: list[Path] = []
    for root, _, names in os.walk(extract_dir):
        for name in sorted(names):
            if name.lower().endswith(suffixes):
                files.append(Path(root) / name)
    return files


def find_css(extract_dir: Path) -> Path | None:
    """Return the first CSS file in the EPUB, or None."""
    return next(extract_dir.rglob("*.css"), None)


def find_toc_ncx(extract_dir: Path) -> Path | None:
    """Return the toc.ncx (EPUB 2 navigation) if present."""
    return next(extract_dir.rglob("toc.ncx"), None)
