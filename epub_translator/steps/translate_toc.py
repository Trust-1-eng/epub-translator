"""Step 2: translate the EPUB's TOC navigation (toc.ncx) via Claude.

toc.ncx is a separate XML file in the EPUB. The HTML translator (step 1) does
not touch it. This step gathers all <text> entries, sends them to Claude in a
single batch, then replaces the originals with the translations.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...
    python -m epub_translator.steps.translate_toc --epub book.epub \\
        --target-lang Russian [--book-context "racing book"]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

from epub_translator.epub_utils import find_toc_ncx, open_epub, repack_epub


def _claude_batch_translate(
    items: list[str], target_lang: str, model: str, book_context: str, api_key: str
) -> dict[str, str]:
    """Translate a numbered list of strings in a single Claude call."""
    batch = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(items))
    context_clause = f" for a {book_context}" if book_context else ""
    prompt = (
        f"Translate the following table of contents into {target_lang}"
        f"{context_clause}.\n"
        f"Preserve numbering and format. Each translation on its own line, "
        f"starting with the same number and period.\n"
        f"Use precise terminology. Return only the translations, no comments.\n\n"
        f"{batch}"
    )

    body = json.dumps(
        {
            "model": model,
            "max_tokens": 8192,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
    )
    print("Calling Claude API...")
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = json.loads(resp.read())
    translation = payload["content"][0]["text"]
    print(f"Received {len(translation)} chars")

    out: dict[str, str] = {}
    for line in translation.splitlines():
        m = re.match(r"^\s*(\d+)\.\s*(.+)$", line.strip())
        if m:
            idx = int(m.group(1)) - 1
            if 0 <= idx < len(items):
                out[items[idx]] = m.group(2).strip()
    return out


def translate_toc(
    epub_path: Path, target_lang: str, model: str, book_context: str, api_key: str
) -> None:
    with open_epub(epub_path, prefix="epub_toc_") as work:
        toc_path = find_toc_ncx(work)
        if toc_path is None:
            print("ERROR: toc.ncx not found in EPUB", file=sys.stderr)
            sys.exit(1)

        toc = toc_path.read_text(encoding="utf-8")
        unique_texts = list(dict.fromkeys(re.findall(r"<text>([^<]+)</text>", toc)))
        print(f"Unique TOC entries: {len(unique_texts)}")

        translations = _claude_batch_translate(
            unique_texts, target_lang, model, book_context, api_key
        )
        print(f"Translated: {len(translations)}/{len(unique_texts)}")

        for en, ru in translations.items():
            toc = re.sub(
                f"<text>{re.escape(en)}</text>",
                f"<text>{ru}</text>",
                toc,
            )
        toc_path.write_text(toc, encoding="utf-8")
        print("toc.ncx updated")

        repack_epub(work, epub_path)

    print(f"\nEPUB repacked: {epub_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Translate EPUB TOC via Claude API")
    parser.add_argument("--epub", required=True, type=Path, help="Path to EPUB")
    parser.add_argument(
        "--target-lang",
        default="Russian",
        help="Target language name in English (default: Russian)",
    )
    parser.add_argument(
        "--model",
        default="claude-sonnet-4-6",
        help="Anthropic model id (default: claude-sonnet-4-6)",
    )
    parser.add_argument(
        "--book-context",
        default="",
        help="Optional context, e.g. 'racing book' for better terminology",
    )
    parser.add_argument(
        "--api-key",
        help="Anthropic API key (or set ANTHROPIC_API_KEY)",
    )
    args = parser.parse_args()

    api_key = args.api_key or os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print(
            "ERROR: ANTHROPIC_API_KEY not set and --api-key not provided.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not args.epub.exists():
        print(f"ERROR: file not found: {args.epub}", file=sys.stderr)
        sys.exit(1)

    translate_toc(args.epub, args.target_lang, args.model, args.book_context, api_key)


if __name__ == "__main__":
    main()
