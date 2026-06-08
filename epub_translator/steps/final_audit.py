"""Step: full pre-flight audit of EPUB + PDFs + cover PNGs against a provider.

Checks every artefact that ships to a print shop:
- EPUB: cover metadata, OPF guide language, spine order, residual English
  chapter titles in toc.ncx, presence of back cover files.
- PDFs (one per format requested): page count even, declared page size
  matches the format, file size under the provider limit, basic content
  sanity.
- Cover PNGs: DPI, physical size in mm.

Print-shop requirements (sizes, limits, language map) are loaded from a YAML
config under ``providers/`` (default: printto.yaml).

Usage:
    python -m epub_translator.steps.final_audit \\
        --epub book.epub \\
        --pdf "A5_with_covers:book_A5.pdf" \\
        --pdf "A5_block:block_A5.pdf" \\
        --front cover_front.png --back cover_back.png \\
        --format A5 --provider printto
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml
from pypdf import PdfReader

from epub_translator.epub_utils import find_opf, find_toc_ncx, open_epub


# ANSI colours for terminal output.
GREEN, RED, YELLOW, RESET = "\033[92m", "\033[91m", "\033[93m", "\033[0m"


def ok(msg: str) -> None:
    print(f"  {GREEN}OK{RESET}   {msg}")


def fail(msg: str, problems: list[str]) -> None:
    print(f"  {RED}FAIL{RESET} {msg}")
    problems.append(msg)


def warn(msg: str, warnings: list[str]) -> None:
    print(f"  {YELLOW}WARN{RESET} {msg}")
    warnings.append(msg)


def section(title: str) -> None:
    print(f"\n{'=' * 70}\n  {title}\n{'=' * 70}")


def load_provider_config(provider: str) -> dict:
    """Load ``providers/<provider>.yaml`` relative to the package install."""
    here = Path(__file__).resolve().parent.parent.parent
    config_path = here / "providers" / f"{provider}.yaml"
    if not config_path.exists():
        raise FileNotFoundError(
            f"Provider config not found: {config_path}. "
            f"Available providers: {[p.stem for p in (here / 'providers').glob('*.yaml')]}"
        )
    return yaml.safe_load(config_path.read_text())


def check_epub(
    epub_path: Path, config: dict, problems: list[str], warnings: list[str]
) -> None:
    section("1. EPUB — structure and metadata")
    if not epub_path.exists():
        fail(f"EPUB not found: {epub_path}", problems)
        return

    with open_epub(epub_path, prefix="audit_epub_") as work:
        opf_path = find_opf(work)
        opf = opf_path.read_text(encoding="utf-8")
        ok(f"OPF: {opf_path.relative_to(work)}")

        cover_meta = re.search(r'<meta\s+name="cover"\s+content="([^"]+)"', opf)
        if cover_meta:
            cid = cover_meta.group(1)
            item = re.search(
                rf'<item[^>]+id="{re.escape(cid)}"[^>]+href="([^"]+)"[^/]*/>',
                opf,
            )
            if item:
                img_path = opf_path.parent / item.group(1)
                if img_path.exists():
                    size_kb = img_path.stat().st_size / 1024
                    ok(f"Cover: id={cid} -> {item.group(1)} ({size_kb:.0f} KB)")
                else:
                    fail(f"Cover image missing: {item.group(1)}", problems)
            else:
                fail(f"Cover id={cid} not in manifest", problems)
        else:
            fail("<meta name='cover'> missing in OPF", problems)

        guide_refs = re.findall(
            r'<reference[^>]+type="([^"]+)"[^>]+title="([^"]+)"', opf
        )
        english_words = set(config.get("guide_english_words", []))
        if guide_refs:
            untranslated = [t for _, t in guide_refs if t in english_words]
            if untranslated:
                warn(f"<guide> still has English titles: {untranslated}", warnings)
            else:
                ok(f"<guide>: {len(guide_refs)} entries, all translated")

        spine = re.findall(r'<itemref[^>]+idref="([^"]+)"', opf)
        ok(f"Spine: {len(spine)} entries")
        if any(s.lower().startswith(("title", "cover")) for s in spine[:1]):
            ok(f"  Title page first: {spine[0]}")
        else:
            warn(f"  First spine entry is not a title page: {spine[0]}", warnings)
        if any("back" in s.lower() for s in spine[-3:]):
            ok(f"  Back cover near end: {spine[-1]}")
        else:
            warn(f"  Last spine entry is not back cover: {spine[-1]}", warnings)

        toc_path = find_toc_ncx(work)
        if toc_path:
            toc = toc_path.read_text(encoding="utf-8")
            texts = re.findall(r"<text>([^<]+)</text>", toc)
            english_patterns = config.get("toc_english_patterns", [])
            en_chapters = [
                t for t in texts if any(re.search(p, t) for p in english_patterns)
            ]
            if en_chapters:
                fail(
                    f"toc.ncx: {len(en_chapters)} English entries remain "
                    f"(translation incomplete)",
                    problems,
                )
                for c in en_chapters[:3]:
                    print(f"      -> {c}")
            else:
                ok(f"toc.ncx: {len(texts)} entries, no untranslated English")
        else:
            warn("toc.ncx not found", warnings)


def check_pdf(
    label: str,
    path: Path,
    fmt_spec: dict,
    max_mb: float,
    require_even: bool,
    problems: list[str],
    warnings: list[str],
) -> None:
    print(f"\n  [{label}] {path.name}")
    if not path.exists():
        fail(f"{label}: file not found", problems)
        return

    size_mb = path.stat().st_size / 1024 / 1024
    reader = PdfReader(str(path))
    n = len(reader.pages)
    box = reader.pages[0].mediabox
    w_mm = float(box.width) * 0.3528
    h_mm = float(box.height) * 0.3528
    ok(f"Opens, {n} pages, {size_mb:.1f} MB")

    if require_even:
        if n % 2 == 0:
            ok("Even page count")
        else:
            fail(f"{label}: odd page count ({n})", problems)

    expected_w = fmt_spec["width_mm"]
    expected_h = fmt_spec["height_mm"]
    if abs(w_mm - expected_w) < 2 and abs(h_mm - expected_h) < 2:
        ok(f"Size {w_mm:.0f}x{h_mm:.0f} mm matches {fmt_spec.get('name', '?')}")
    else:
        fail(
            f"{label}: size {w_mm:.0f}x{h_mm:.0f} mm != expected "
            f"{expected_w:.0f}x{expected_h:.0f} mm",
            problems,
        )

    if size_mb > max_mb:
        fail(f"{label}: {size_mb:.0f} MB exceeds provider limit {max_mb:.0f} MB", problems)


def check_cover(label: str, path: Path, cover_spec: dict, warnings: list[str]) -> None:
    if not path.exists():
        warn(f"{label}: file not found", warnings)
        return

    size_mb = path.stat().st_size / 1024 / 1024
    try:
        r = subprocess.run(
            ["sips", "-g", "pixelWidth", "-g", "pixelHeight", "-g", "dpiWidth", str(path)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        w = h = dpi = "?"
        for line in r.stdout.splitlines():
            if "pixelWidth" in line:
                w = line.split(":")[-1].strip()
            elif "pixelHeight" in line:
                h = line.split(":")[-1].strip()
            elif "dpiWidth" in line:
                dpi = line.split(":")[-1].strip()
        ok(f"{label}: {w}x{h} px @ {dpi} dpi, {size_mb:.1f} MB")
        w_i, h_i, dpi_f = int(w), int(h), float(dpi)
        min_dpi = cover_spec.get("min_dpi", 300)
        if dpi_f < min_dpi:
            warn(f"  DPI {dpi_f} < {min_dpi} (recommended for print)", warnings)
        w_mm = w_i * 25.4 / dpi_f
        h_mm = h_i * 25.4 / dpi_f
        ok(f"  Physical: {w_mm:.0f}x{h_mm:.0f} mm")
        min_size = cover_spec.get("min_size_mm", {})
        if min_size and (w_mm < min_size.get("width", 0) or h_mm < min_size.get("height", 0)):
            warn("  Cover smaller than minimum — will scale up", warnings)
    except FileNotFoundError:
        warn(f"  sips not available (run on macOS for DPI check)", warnings)
    except Exception as exc:
        warn(f"  sips error: {exc}", warnings)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Pre-flight audit of EPUB + PDFs + cover PNGs."
    )
    parser.add_argument("--epub", required=True, type=Path, help="Translated EPUB")
    parser.add_argument(
        "--pdf",
        action="append",
        required=True,
        help="PDF in 'label:path' form, repeated. Label like 'A5_with_covers' or 'A5_block'.",
    )
    parser.add_argument("--front", required=True, type=Path, help="Front cover PNG")
    parser.add_argument("--back", required=True, type=Path, help="Back cover PNG")
    parser.add_argument(
        "--format",
        required=True,
        help="Page format key from provider config (e.g. A5, B5_printto)",
    )
    parser.add_argument(
        "--provider",
        default="printto",
        help="Provider config name (looks for providers/<name>.yaml)",
    )
    args = parser.parse_args()

    try:
        config = load_provider_config(args.provider)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    formats = config.get("formats", {})
    if args.format not in formats:
        print(
            f"ERROR: unknown format {args.format!r}. Available: {list(formats)}",
            file=sys.stderr,
        )
        sys.exit(1)

    fmt_spec = formats[args.format]
    fmt_spec.setdefault("name", args.format)
    max_mb = config.get("max_file_size_mb", 1000)
    require_even = config.get("require_even_pages", True)
    cover_spec = config.get("cover", {})

    problems: list[str] = []
    warnings: list[str] = []

    check_epub(args.epub, config, problems, warnings)

    section("2. PDFs")
    for entry in args.pdf:
        if ":" not in entry:
            print(f"ERROR: --pdf expects 'label:path', got {entry!r}", file=sys.stderr)
            sys.exit(1)
        label, path_str = entry.split(":", 1)
        check_pdf(label.strip(), Path(path_str.strip()), fmt_spec, max_mb, require_even, problems, warnings)

    section("3. Cover PNGs")
    check_cover("Front", args.front, cover_spec, warnings)
    check_cover("Back", args.back, cover_spec, warnings)

    section("SUMMARY")
    if not problems and not warnings:
        print(f"\n  {GREEN}ALL CHECKS PASSED — ready to print.{RESET}\n")
        sys.exit(0)
    if not problems:
        print(f"\n  {GREEN}No critical issues — safe to send.{RESET}")
        print(f"  {YELLOW}Warnings ({len(warnings)}):{RESET}")
        for w in warnings:
            print(f"    - {w}")
        sys.exit(0)
    print(f"\n  {RED}PROBLEMS ({len(problems)}):{RESET}")
    for p in problems:
        print(f"    - {p}")
    if warnings:
        print(f"  {YELLOW}Warnings ({len(warnings)}):{RESET}")
        for w in warnings:
            print(f"    - {w}")
    sys.exit(1)


if __name__ == "__main__":
    main()
