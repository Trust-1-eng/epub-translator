"""Step: quick audit of a PDF — empty pages, short pages, broken sentences.

Reports:
- Pages with no extractable text.
- Very short pages (<50 chars) — usually image-only.
- Short pages (50-200 chars) — possibly under-filled.
- Pages where a sentence appears to be split across a page break.

Usage:
    python -m epub_translator.steps.pdf_audit --pdf book.pdf [--pdf other.pdf ...]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pypdf import PdfReader


def audit(path: Path) -> None:
    print(f"\n{'=' * 70}\n  {path}\n{'=' * 70}")
    reader = PdfReader(str(path))
    n = len(reader.pages)
    texts: list[str] = []
    for page in reader.pages:
        try:
            texts.append(page.extract_text() or "")
        except Exception:
            texts.append("")

    empty: list[int] = []
    very_short: list[tuple[int, int, str]] = []
    short: list[tuple[int, int, str]] = []

    for i, text in enumerate(texts):
        chars = len(text.strip())
        if chars == 0:
            empty.append(i + 1)
        elif chars < 50:
            very_short.append((i + 1, chars, text.strip()[:60]))
        elif chars < 200:
            short.append((i + 1, chars, text.strip()[:80].replace("\n", " ")))

    print(f"Total pages:     {n}")
    print(f"Empty (0 chars): {len(empty)}")
    if empty:
        print(f"  -> {empty}")
    print(
        f"Very short (<50): {len(very_short)} (often image-only or end-of-chapter)"
    )
    for p, c, t in very_short[:20]:
        print(f"  p{p} ({c}): {t!r}")
    print(f"Short (50-200):  {len(short)}")
    for p, c, t in short[:15]:
        print(f"  p{p} ({c}): {t!r}")

    suspicious: list[tuple[int, int, str, str]] = []
    for i in range(len(texts) - 1):
        cur = texts[i].rstrip()
        nxt = texts[i + 1].lstrip()
        if len(cur) < 50 or len(nxt) < 50:
            continue
        last_char = cur[-1] if cur else ""
        next_first = nxt[0] if nxt else ""
        if last_char not in '.!?:»)"…' and next_first.islower():
            suspicious.append((i + 1, i + 2, cur[-50:], nxt[:50]))
    print(f"\nSuspicious sentence breaks: {len(suspicious)}")
    for p1, p2, t1, t2 in suspicious[:10]:
        print(f"  p{p1} -> p{p2}: ...{t1!r} || {t2!r}...")

    avg = sum(len(t) for t in texts) / n
    mx = max(len(t) for t in texts)
    print(f"\nAvg fill: {avg:.0f} chars/page, max: {mx} chars")


def main() -> None:
    parser = argparse.ArgumentParser(description="Quick audit of a PDF book.")
    parser.add_argument(
        "--pdf", action="append", required=True, type=Path,
        help="PDF to audit. Repeat for multiple files.",
    )
    args = parser.parse_args()

    for path in args.pdf:
        if not path.exists():
            print(f"ERROR: file not found: {path}", file=sys.stderr)
            sys.exit(1)

    for path in args.pdf:
        audit(path)


if __name__ == "__main__":
    main()
