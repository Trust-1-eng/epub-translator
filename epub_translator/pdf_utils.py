"""Shared PDF helpers — page sizes, full-bleed image pages, even-page padding."""
from __future__ import annotations

import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


# 1 PostScript point = 0.3527777... mm. Use the conventional rounded constant.
PT_TO_MM = 0.3528


def page_size_mm(reader: PdfReader, page_index: int = 0) -> tuple[float, float]:
    """Return the (width, height) of a page in millimetres."""
    box = reader.pages[page_index].mediabox
    return float(box.width) * PT_TO_MM, float(box.height) * PT_TO_MM


def render_image_pdf(image_path: Path, width_mm: float, height_mm: float) -> Path:
    """Create a single-page PDF with ``image_path`` rendered full-bleed.

    Returns the path of the temp PDF the caller is responsible for cleaning up.
    """
    tmp = Path(tempfile.NamedTemporaryFile(suffix=".pdf", delete=False).name)
    c = canvas.Canvas(str(tmp), pagesize=(width_mm * mm, height_mm * mm))
    c.drawImage(
        str(image_path),
        0,
        0,
        width_mm * mm,
        height_mm * mm,
        preserveAspectRatio=False,
    )
    c.save()
    return tmp


def replace_first_last_pages(
    pdf_path: Path,
    front_image: Path,
    back_image: Path,
    width_mm: float,
    height_mm: float,
) -> None:
    """In-place replace page 1 and page N of ``pdf_path`` with full-bleed images.

    Print shops require borderless cover pages without page numbers. The
    intermediate pages (2..N-1) are kept as-is.
    """
    front_pdf = render_image_pdf(front_image, width_mm, height_mm)
    back_pdf = render_image_pdf(back_image, width_mm, height_mm)
    try:
        reader = PdfReader(str(pdf_path))
        n = len(reader.pages)
        if n < 2:
            raise ValueError(f"PDF must have at least 2 pages, has {n}")

        writer = PdfWriter()
        writer.add_page(PdfReader(str(front_pdf)).pages[0])
        for i in range(1, n - 1):
            writer.add_page(reader.pages[i])
        writer.add_page(PdfReader(str(back_pdf)).pages[0])

        with open(pdf_path, "wb") as fh:
            writer.write(fh)
    finally:
        front_pdf.unlink(missing_ok=True)
        back_pdf.unlink(missing_ok=True)


def ensure_even_pages(pdf_path: Path) -> bool:
    """Append a blank page to ``pdf_path`` if its page count is odd.

    Returns True if a blank page was added, False if already even.
    """
    reader = PdfReader(str(pdf_path))
    n = len(reader.pages)
    if n % 2 == 0:
        return False
    writer = PdfWriter()
    for p in reader.pages:
        writer.add_page(p)
    box = reader.pages[0].mediabox
    writer.add_blank_page(width=float(box.width), height=float(box.height))
    with open(pdf_path, "wb") as fh:
        writer.write(fh)
    return True
