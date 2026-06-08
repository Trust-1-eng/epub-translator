#!/usr/bin/env python3
"""Orchestrator: run the full EPUB -> translated EPUB pipeline in one command.

Steps executed (depending on provided arguments):

  1. translate_html — translate body text via chosen engine.
  2. translate_toc  — translate toc.ncx via Claude (if --translate-toc).
  3. clean_epub     — remove legacy section, translate <guide>.
  4. covers add-front + add-back   — install new covers.
  5. typography     — inject print-quality CSS.
  6. block_only     — produce an additional "block-only" EPUB for separate-cover printing.

PDF post-processing (replace-covers, make-even, audits) is left to the user
because it requires intermediate Calibre conversion EPUB -> PDF, which is
non-deterministic depending on installed fonts and Calibre version.

Example:
    python runner.py book.epub \\
        --engine claude --api-key $ANTHROPIC_API_KEY \\
        --source en --target ru \\
        --front cover_front.png --back cover_back.png \\
        --translate-toc --book-context "racing book" \\
        --remove-section Section0037.xhtml \\
        --output-dir ./out
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from epub_translator.engines import get_engine
from epub_translator.steps.block_only import make_block_only
from epub_translator.steps.clean_epub import clean_epub, DEFAULT_GUIDE_TRANSLATIONS
from epub_translator.steps.covers import add_back, add_front
from epub_translator.steps.translate_html import translate_epub
from epub_translator.steps.translate_toc import translate_toc
from epub_translator.steps.typography import apply_typography


def banner(title: str) -> None:
    print(f"\n{'#' * 70}")
    print(f"# {title}")
    print(f"{'#' * 70}\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the full EPUB translation + print-prep pipeline.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("input", type=Path, help="Source EPUB")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("./out"),
        help="Where to put the translated EPUB and block-only copy (default: ./out)",
    )
    # Translation
    parser.add_argument(
        "--engine",
        choices=["google", "deepl", "claude"],
        default="google",
        help="Translation engine for body text (default: google)",
    )
    parser.add_argument(
        "--api-key",
        help="API key for DeepL/Claude. Falls back to DEEPL_API_KEY / ANTHROPIC_API_KEY.",
    )
    parser.add_argument("--source", default="en", help="Source language (default: en)")
    parser.add_argument("--target", default="ru", help="Target language (default: ru)")
    parser.add_argument(
        "--translate-toc",
        action="store_true",
        help="Also translate toc.ncx via Claude (requires ANTHROPIC_API_KEY or --api-key)",
    )
    parser.add_argument(
        "--book-context",
        default="",
        help="Optional context for Claude TOC translation, e.g. 'racing book'",
    )
    # Cleaning
    parser.add_argument(
        "--remove-section",
        help="Filename of a legacy section to delete (e.g. Section0037.xhtml)",
    )
    # Covers
    parser.add_argument("--front", type=Path, help="Front cover PNG to install")
    parser.add_argument("--back", type=Path, help="Back cover PNG to install")
    # Typography
    parser.add_argument(
        "--no-important",
        action="store_true",
        help="Use soft typography rules without !important",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: input not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    translated_path = args.output_dir / f"{args.input.stem}_{args.target}.epub"
    shutil.copy(args.input, translated_path)
    print(f"Working copy: {translated_path}")

    # ── 1. Translate HTML
    banner("Step 1/6 — Translate body text")
    engine_kwargs: dict = {"source": args.source, "target": args.target}
    if args.engine in ("deepl", "claude"):
        env_var = "ANTHROPIC_API_KEY" if args.engine == "claude" else "DEEPL_API_KEY"
        key = args.api_key or os.getenv(env_var)
        if not key:
            print(
                f"ERROR: --api-key not given and {env_var} not set.",
                file=sys.stderr,
            )
            sys.exit(1)
        engine_kwargs["api_key"] = key
    engine = get_engine(args.engine, **engine_kwargs)
    translate_epub(translated_path, translated_path, engine, args.target)

    # ── 2. Translate TOC (optional)
    if args.translate_toc:
        banner("Step 2/6 — Translate TOC via Claude")
        api_key = args.api_key or os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            print("ERROR: ANTHROPIC_API_KEY required for TOC translation.", file=sys.stderr)
            sys.exit(1)
        translate_toc(
            translated_path,
            target_lang={"ru": "Russian", "uk": "Ukrainian", "en": "English"}.get(
                args.target.lower(), args.target
            ),
            model="claude-sonnet-4-6",
            book_context=args.book_context,
            api_key=api_key,
        )

    # ── 3. Clean
    banner("Step 3/6 — Clean EPUB (guide translation, optional section removal)")
    clean_epub(translated_path, args.remove_section, DEFAULT_GUIDE_TRANSLATIONS)

    # ── 4. Covers
    if args.front:
        banner("Step 4a/6 — Front cover")
        add_front(translated_path, args.front)
    if args.back:
        banner("Step 4b/6 — Back cover")
        add_back(translated_path, args.back)

    # ── 5. Typography
    banner("Step 5/6 — Print typography CSS")
    apply_typography(translated_path, important=not args.no_important)

    # ── 6. Block-only copy
    banner("Step 6/6 — Build block-only EPUB (no covers) for printing")
    block_path = args.output_dir / f"{args.input.stem}_{args.target}_block.epub"
    make_block_only(translated_path, block_path)

    print("\n" + "=" * 70)
    print(f"PIPELINE COMPLETE")
    print(f"  Translated EPUB: {translated_path}")
    print(f"  Block-only EPUB: {block_path}")
    print("=" * 70)
    print("\nNext (manual) steps:")
    print(
        "  1. Convert both EPUBs to PDF (Calibre is the de-facto choice).\n"
        "  2. Run pdf_replace_covers, pdf_make_even, pdf_audit on the result.\n"
        "  3. Run final_audit before submitting to print."
    )


if __name__ == "__main__":
    main()
