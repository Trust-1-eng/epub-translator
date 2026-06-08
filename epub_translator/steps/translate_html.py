"""Step 1: translate all HTML/XHTML content inside an EPUB.

The translation engine is pluggable (Google, DeepL, or Claude). Text inside
<script>, <style>, <code>, and <pre> tags is skipped. Images, CSS, and
overall structure are preserved.

Usage:
    # Free, no API key needed:
    python -m epub_translator.steps.translate_html --epub book.epub --engine google

    # Best quality:
    python -m epub_translator.steps.translate_html --epub book.epub --engine claude \\
        --api-key $ANTHROPIC_API_KEY
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import warnings
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

from epub_translator.engines import TranslationEngine, get_engine
from epub_translator.epub_utils import (
    find_content_files,
    find_opf,
    open_epub,
    repack_epub,
)

warnings.filterwarnings("ignore", category=UserWarning)


_SKIP_PARENTS = {"script", "style", "code", "pre"}


def translate_html_file(
    filepath: Path, engine: TranslationEngine, file_num: int, total: int
) -> int:
    """Translate text in one HTML file. Returns the number of nodes translated."""
    content = filepath.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(content, "lxml")

    nodes: list[NavigableString] = []
    for element in soup.find_all(string=True):
        if element.parent and element.parent.name in _SKIP_PARENTS:
            continue
        text = element.strip()
        if text and len(text) > 1:
            nodes.append(element)

    if not nodes:
        return 0

    translated = 0
    for i, node in enumerate(nodes):
        original = str(node).strip()
        if not original or len(original) <= 1:
            continue
        result = engine.translate(original)
        if result and result != original:
            node.replace_with(NavigableString(result))
            translated += 1
        if i % 10 == 0:
            pct = min(100, int((i + 1) / len(nodes) * 100))
            print(
                f"  [{file_num}/{total}] {pct}% ({translated} translated)",
                end="\r",
            )

    filepath.write_text(str(soup), encoding="utf-8")
    print(f"  [{file_num}/{total}] done: {translated} fragments" + " " * 20)
    return translated


def update_language_metadata(opf_path: Path, target_lang: str) -> None:
    """Set <dc:language> and annotate <dc:title> with a translation marker."""
    content = opf_path.read_text(encoding="utf-8")
    content = re.sub(
        r"<dc:language>[^<]+</dc:language>",
        f"<dc:language>{target_lang}</dc:language>",
        content,
    )
    content = re.sub(
        r"<dc:title>([^<]+)</dc:title>",
        rf"<dc:title>\1 ({target_lang.upper()})</dc:title>",
        content,
    )
    opf_path.write_text(content, encoding="utf-8")


def translate_epub(
    input_path: Path, output_path: Path, engine: TranslationEngine, target_lang: str
) -> None:
    """End-to-end translation of an EPUB file."""
    print(f"\n{'=' * 55}")
    print(f"  EPUB TRANSLATOR")
    print(f"  Engine: {engine.name}")
    print(f"  Input:  {input_path}")
    print(f"  Output: {output_path}")
    print(f"{'=' * 55}\n")

    with open_epub(input_path, prefix="epub_translate_") as work:
        content_files = find_content_files(work)
        print(f"  Content files: {len(content_files)}")

        total_chars = sum(
            len(BeautifulSoup(f.read_text(encoding="utf-8", errors="ignore"), "lxml").get_text())
            for f in content_files
        )
        print(f"  Total text chars: ~{total_chars:,}\n")

        total = 0
        for idx, fp in enumerate(content_files, 1):
            print(f"  File: {fp.name}")
            total += translate_html_file(fp, engine, idx, len(content_files))

        update_language_metadata(find_opf(work), target_lang)
        repack_epub(work, output_path)

    print(f"\n{'=' * 55}")
    print(f"  DONE")
    print(f"  Fragments translated: {total}")
    print(f"  Size: {output_path.stat().st_size / 1024 / 1024:.1f} MB")
    print(f"{'=' * 55}\n")


def _resolve_api_key(args: argparse.Namespace) -> str:
    """Get the API key for engines that require one."""
    if args.api_key:
        return args.api_key
    env_var = "ANTHROPIC_API_KEY" if args.engine == "claude" else "DEEPL_API_KEY"
    key = os.getenv(env_var)
    if not key:
        print(
            f"ERROR: --api-key not provided and {env_var} is not set.",
            file=sys.stderr,
        )
        sys.exit(1)
    return key


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Translate the text inside an EPUB while preserving layout."
    )
    parser.add_argument("--epub", required=True, type=Path, help="Source EPUB")
    parser.add_argument(
        "--output",
        type=Path,
        help="Output EPUB (default: <input>_<target>.epub)",
    )
    parser.add_argument(
        "--engine",
        choices=["google", "deepl", "claude"],
        default="google",
        help="Translation engine (default: google)",
    )
    parser.add_argument(
        "--api-key",
        help="API key for DeepL/Claude (or set DEEPL_API_KEY / ANTHROPIC_API_KEY)",
    )
    parser.add_argument("--source", default="en", help="Source language (default: en)")
    parser.add_argument("--target", default="ru", help="Target language (default: ru)")
    args = parser.parse_args()

    if not args.epub.exists():
        print(f"ERROR: file not found: {args.epub}", file=sys.stderr)
        sys.exit(1)

    output = args.output or args.epub.with_name(f"{args.epub.stem}_{args.target}.epub")

    kwargs: dict = {"source": args.source, "target": args.target}
    if args.engine in ("deepl", "claude"):
        kwargs["api_key"] = _resolve_api_key(args)
    engine = get_engine(args.engine, **kwargs)

    translate_epub(args.epub, output, engine, args.target)


if __name__ == "__main__":
    main()
