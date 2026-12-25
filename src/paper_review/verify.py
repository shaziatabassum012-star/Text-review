"""Check every quote in a review against the text of the paper."""

import re
import unicodedata
from dataclasses import dataclass

from paper_review.extract import Paper, Passage
from paper_review.schema import SECTIONS, Point, Review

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


def check_review(review: Review, paper: Paper) -> CheckedReview:
    index = _QuoteIndex(paper.passages)
    return CheckedReview(
        review,
        {
            section: tuple(_check_point(point, index) for point in getattr(review, section))
            for section in SECTIONS
        },
    )


def _check_point(point: Point, index: "_QuoteIndex") -> CheckedPoint:
    found: list[VerifiedQuote] = []
    rejected: list[str] = []
    for evidence in point.evidence:
        passage = index.find(evidence.quote, evidence.passage_id)
        if passage:
            found.append(VerifiedQuote(evidence.quote.strip(), passage.id, passage.page))
        else:
            rejected.append(evidence.quote.strip())
    return CheckedPoint(point, tuple(found), tuple(rejected))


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
