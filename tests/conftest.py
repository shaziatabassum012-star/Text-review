from pathlib import Path

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

from paper_review.figures import FigurePages, PageImage

# An invented study, so the tests need no real paper.
PAGES = [
    "<b>Effect of blue light on seedling height</b><br/>"
    "We asked whether blue light changes the height of cress seedlings. "
    "Forty seedlings were assigned to blue or white light by tray position. "
    + "Seedlings were watered daily and kept at twenty degrees throughout the study. "
    * 12,
    "Results. Mean height was 4.2 cm under blue light and 5.1 cm under white light "
    "(t = 2.4, p = 0.02). Three seedlings died and were excluded. "
    + "Heights were measured with a ruler by one observer who knew the groups. " * 12
    + "<br/>Fig. 1. Mean height by group, with standard errors.",
]


def write_pdf(path: Path, pages: list[str], **options) -> Path:
    style = getSampleStyleSheet()["BodyText"]
    story = []
    for page in pages:
        story += [Paragraph(page, style), PageBreak()]
    SimpleDocTemplate(str(path), pagesize=A4, **options).build(story)
    return path


@pytest.fixture
def paper_pdf(tmp_path: Path) -> Path:
    return write_pdf(tmp_path / "paper.pdf", PAGES)


@pytest.fixture
def figures() -> FigurePages:
    return FigurePages(images=(PageImage(2, b"jpeg"),))
