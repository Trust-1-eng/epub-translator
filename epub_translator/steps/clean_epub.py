"""Step 3: clean an EPUB before adding new covers.

- Optionally delete a legacy file (e.g. a black-and-white cover that came with
  the source EPUB and should not appear in your translated version).
- Translate the OPF <guide> section so Apple Books displays Russian / Ukrainian /
  whatever-target labels in its sidebar.

Usage:
    python -m epub_translator.steps.clean_epub --epub book.epub \\
        [--remove-section Section0037.xhtml]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from epub_translator.epub_utils import find_opf, open_epub, repack_epub


# Default English -> Russian map. Override via the --guide-map JSON option if
# you target a different language.
DEFAULT_GUIDE_TRANSLATIONS: dict[str, str] = {
    "Cover": "Обложка",
    "Acknowledgements": "Благодарности",
    "Acknowledgments": "Благодарности",
    "Foreword": "Предисловие",
    "Preface": "Введение",
    "Introduction": "Введение",
    "Table of Contents": "Оглавление",
    "Contents": "Оглавление",
    "Title Page": "Титульная страница",
}


def clean_epub(
    epub_path: Path,
    remove_section: str | None,
    guide_translations: dict[str, str],
) -> None:
    with open_epub(epub_path, prefix="epub_clean_") as work:
        opf_path = find_opf(work)
        opf = opf_path.read_text(encoding="utf-8")

        if remove_section:
            for found in work.rglob(remove_section):
                found.unlink()
                print(f"Removed file: {found.relative_to(work)}")
            opf = re.sub(
                rf'\s*<item[^/]*href="[^"]*{re.escape(remove_section)}"[^/]*/>',
                "",
                opf,
            )
            stem = Path(remove_section).stem
            opf = re.sub(
                rf'\s*<itemref[^/]*idref="{re.escape(stem)}[^"]*"[^/]*/>',
                "",
                opf,
            )
            print(f"{remove_section} removed from manifest and spine")

        for en, ru in guide_translations.items():
            opf = re.sub(f'title="{en}"', f'title="{ru}"', opf)
        print(f"Guide section translated ({len(guide_translations)} mappings)")

        opf_path.write_text(opf, encoding="utf-8")
        repack_epub(work, epub_path)

    print(f"\nEPUB repacked: {epub_path}")
    print(f"Size: {epub_path.stat().st_size / 1024 / 1024:.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Clean EPUB: remove legacy section, translate OPF guide"
    )
    parser.add_argument("--epub", required=True, type=Path, help="Path to EPUB")
    parser.add_argument(
        "--remove-section",
        default=None,
        help="Filename of legacy section to delete, e.g. Section0037.xhtml",
    )
    args = parser.parse_args()

    if not args.epub.exists():
        print(f"ERROR: file not found: {args.epub}", file=sys.stderr)
        sys.exit(1)

    clean_epub(args.epub, args.remove_section, DEFAULT_GUIDE_TRANSLATIONS)


if __name__ == "__main__":
    main()
