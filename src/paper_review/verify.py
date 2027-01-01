"""Check the quotes and figure references in a review against the paper."""

import re
import unicodedata
from dataclasses import dataclass

from paper_review.extract import Paper, Passage
from paper_review.figures import FigurePages
from paper_review.schema import SECTIONS, FigureReading, Point, Review

MIN_QUOTE_CHARACTERS = 12


@dataclass(frozen=True)
class VerifiedQuote:
    quote: str
    passage_id: str
    page: int


@dataclass(frozen=True)
class CheckedPoint:
    point: Point
    quotes: tuple[VerifiedQuote, ...]
    rejected_quotes: tuple[str, ...]
    figures: tuple[FigureReading, ...] = ()
    rejected_figures: tuple[FigureReading, ...] = ()

    @property
    def supported(self) -> bool:
        return bool(self.quotes)


@dataclass(frozen=True)
class CheckedReview:
    review: Review
    sections: dict[str, tuple[CheckedPoint, ...]]

    def supported(self, section: str) -> list[CheckedPoint]:
        return [point for point in self.sections[section] if point.supported]

    @property
    def unsupported(self) -> list[tuple[str, CheckedPoint]]:
        return [
            (section, point)
            for section, points in self.sections.items()
            for point in points
            if not point.supported
        ]


def check_review(review: Review, paper: Paper, figures: FigurePages) -> CheckedReview:
    index = _QuoteIndex(paper.passages)
    page_texts = {
        page: normalize(" ".join(p.text for p in paper.passages if p.page == page))
        for page in figures.shown
    }
    return CheckedReview(
        review,
        {
            section: tuple(
                _check_point(point, index, page_texts) for point in getattr(review, section)
            )
            for section in SECTIONS
        },
    )


def _check_point(point: Point, index: "_QuoteIndex", page_texts: dict[int, str]) -> CheckedPoint:
    found: list[VerifiedQuote] = []
    rejected: list[str] = []
    for evidence in point.evidence:
        passage = index.find(evidence.quote, evidence.passage_id)
        if passage:
            found.append(VerifiedQuote(evidence.quote.strip(), passage.id, passage.page))
        else:
            rejected.append(evidence.quote.strip())
    readings = {True: [], False: []}
    for figure in point.figures:
        readings[_is_on_page(figure, page_texts)].append(figure)
    return CheckedPoint(
        point, tuple(found), tuple(rejected), tuple(readings[True]), tuple(readings[False])
    )


def _is_on_page(figure: FigureReading, page_texts: dict[int, str]) -> bool:
    """Check that the page was shown and names the figure. What was read there is not checked."""
    label = _normalize_label(figure.label)
    text = _normalize_label(page_texts.get(figure.page, ""))
    return bool(label) and bool(re.search(re.escape(label) + r"(?!\d)", text))


def _normalize_label(text: str) -> str:
    """Treat "Figure 3", "Fig. 3" and "Fig 3" as the same."""
    return re.sub(r"fig(?:ure|\.)?\s?(?=s?\d)", "fig", normalize(text))


class _QuoteIndex:
    """Finds a quote in the paper, including one that runs across two passages."""

    def __init__(self, passages: tuple[Passage, ...]) -> None:
        self._starts: list[tuple[int, Passage]] = []
        self._by_id: dict[str, tuple[int, int]] = {}
        parts: list[str] = []
        position = 0
        for passage in passages:
            text = normalize(passage.text)
            if re.search(r"[\d.,]$", "".join(parts[-1:])) and text[:1].isdigit():
                parts.append(" ")
                position += 1
            self._starts.append((position, passage))
            self._by_id[passage.id] = (position, position + len(text))
            parts.append(text)
            position += len(text)
        self._text = "".join(parts)

    def find(self, quote: str, cited_id: str) -> Passage | None:
        needle = normalize(quote)
        if len(needle) < MIN_QUOTE_CHARACTERS:
            return None
        pattern = _whole_number_pattern(needle)
        match = None
        if cited_id in self._by_id:
            match = pattern.search(self._text, *self._by_id[cited_id])
        match = match or pattern.search(self._text)
        if not match:
            return None
        return [passage for start, passage in self._starts if start <= match.start()][-1]


def _whole_number_pattern(needle: str) -> re.Pattern[str]:
    """Match the quote, but not when it cuts a number short: "12 died" is not in "112 died"."""
    before = r"(?<![\d.,\u2212])" if needle[0].isdigit() else ""
    after = r"(?![.,]?\d)" if needle[-1].isdigit() else ""
    return re.compile(before + re.escape(needle) + after)


def normalize(text: str) -> str:
    """Keep what carries meaning and drop what PDF extraction changes.

    Spaces, hyphens and quote marks vary between a PDF's text and a faithful copy of it.
    Signs, decimal points and comparison symbols are kept, because "p < 0.05" and
    "p > 0.05" must never match.
    """
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"[\u2010-\u2015\u2212-](?=\s?\.?\d)", "\u2212", text)
    # Keep "Table 1 15 patients" apart from "115", and "in 2010. 12 died" apart from "0.12".
    text = re.sub(r"(?<=[\d.,])\s+(?=\d)", "\ue000", text)
    text = re.sub(r"[\s\u00ad\u2010-\u2015\-'\"\u2018-\u201f]", "", text)
    return text.replace("\ue000", " ")
