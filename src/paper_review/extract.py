"""Turn a PDF into numbered passages that a review can point to."""

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

TARGET_WORDS = 90
MAX_WORDS = 160
MIN_WORDS_IN_PAPER = 200

_SENTENCE_END = re.compile(r"[.!?][\"'”’)\]]*$")


class ExtractionError(Exception):
    """The PDF could not be turned into reviewable text."""


@dataclass(frozen=True)
class Passage:
    id: str
    page: int
    text: str


@dataclass(frozen=True)
class Paper:
    source: str
    page_count: int
    passages: tuple[Passage, ...]
    pages_without_text: tuple[int, ...] = ()


def extract_paper(path: Path) -> Paper:
    """Read a PDF and split each page into passages named like ``p3-2``."""
    try:
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError(
                "The PDF is password protected. Remove the password and try again."
            )
        pages = [page.extract_text() or "" for page in reader.pages]
    except OSError as error:
        raise ExtractionError(f"Could not open {path}: {error.strerror or error}") from error
    except PyPdfError as error:
        raise ExtractionError(f"Could not read {path.name} as a PDF: {error}") from error

    passages: list[Passage] = []
    empty_pages: list[int] = []
    for number, page_text in enumerate(pages, start=1):
        chunks = split_passages(page_text)
        if not chunks:
            empty_pages.append(number)
        passages.extend(
            Passage(id=f"p{number}-{index}", page=number, text=chunk)
            for index, chunk in enumerate(chunks, start=1)
        )

    if sum(len(passage.text.split()) for passage in passages) < MIN_WORDS_IN_PAPER:
        raise ExtractionError(
            "Found almost no text in the PDF. It is probably a scan; run it through OCR first."
        )
    return Paper(path.name, len(pages), tuple(passages), tuple(empty_pages))


def split_passages(page_text: str) -> list[str]:
    """Group a page's lines into passages that end at a sentence where possible.

    PDFs rarely mark paragraphs, so passages are sized by word count instead.
    """
    chunks: list[str] = []
    lines: list[str] = []
    words = 0
    for raw_line in page_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lines.append(line)
        words += len(line.split())
        if words >= MAX_WORDS or (words >= TARGET_WORDS and _SENTENCE_END.search(line)):
            chunks.append(_join_lines(lines))
            lines, words = [], 0
    if lines:
        chunks.append(_join_lines(lines))
    return chunks


def _join_lines(lines: list[str]) -> str:
    text = "\n".join(lines)
    # Rejoin words split across lines. A real hyphen at a line end is lost too,
    # which is why quote matching ignores hyphens.
    text = re.sub(r"(?<=[a-z])[-\u00ad]\n(?=[a-z])", "", text)
    return re.sub(r"\s+", " ", text).strip()
