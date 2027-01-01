"""Render the pages that hold figures or tables, so the reviewer can look at them."""

import io
import re
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

LONG_EDGE_PIXELS = 1568
# Claude Code accepts up to 10 MB of input, and base64 adds a third.
MAX_TOTAL_BYTES = 6_000_000
MIN_IMAGE_SHARE_OF_PAGE = 0.04  # skips logos and badges

_CAPTION = re.compile(
    r"^\s*(?:(?:supplementary|extended data)\s+)?(?:fig(?:ure|\.)?|table|scheme)\s*S?\d",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass(frozen=True)
class PageImage:
    page: int
    jpeg: bytes


@dataclass(frozen=True)
class FigurePages:
    images: tuple[PageImage, ...] = ()
    left_out: tuple[int, ...] = ()

    @property
    def shown(self) -> tuple[int, ...]:
        return tuple(image.page for image in self.images)


def render_figure_pages(path: Path, max_total_bytes: int = MAX_TOTAL_BYTES) -> FigurePages:
    """Render whole pages: drawn figures are not stored as images that could be pulled out."""
    images: list[PageImage] = []
    left_out: list[int] = []
    total = 0
    with pdfium.PdfDocument(path) as document:
        for number, page in enumerate(document, start=1):
            if not _has_figure_or_table(page):
                continue
            jpeg = _render(page)
            if total + len(jpeg) > max_total_bytes:
                left_out.append(number)
                continue
            total += len(jpeg)
            images.append(PageImage(number, jpeg))
    return FigurePages(tuple(images), tuple(left_out))


def _has_figure_or_table(page: pdfium.PdfPage) -> bool:
    text = page.get_textpage().get_text_bounded().replace("\r\n", "\n")
    if _CAPTION.search(text):
        return True
    page_area = page.get_width() * page.get_height()
    for image in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = image.get_bounds()
        if (right - left) * (top - bottom) >= MIN_IMAGE_SHARE_OF_PAGE * page_area:
            return True
    return False


def _render(page: pdfium.PdfPage) -> bytes:
    scale = LONG_EDGE_PIXELS / max(page.get_width(), page.get_height())
    buffer = io.BytesIO()
    page.render(scale=scale).to_pil().convert("RGB").save(buffer, "JPEG", quality=88)
    return buffer.getvalue()
