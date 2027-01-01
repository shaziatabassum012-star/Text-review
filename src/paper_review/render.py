"""Write a checked review as Markdown or JSON."""

import re
from typing import Any

from paper_review.extract import Paper
from paper_review.figures import FigurePages
from paper_review.reviewer import ReviewResult
from paper_review.verify import CheckedPoint, CheckedReview

HEADINGS = {
    "summary": "Summary",
    "strengths": "Strengths",
    "weaknesses": "Weaknesses",
    "methods_checks": "Methods checks",
    "statistics_checks": "Statistics checks",
}
BASIS_LABELS = {"inferred": "reviewer's inference", "not_found": "not found in the text"}


def render_markdown(
    checked: CheckedReview, paper: Paper, figures: FigurePages, result: ReviewResult
) -> str:
    review = checked.review
    total = sum(len(points) for points in checked.sections.values())
    unsupported = checked.unsupported
    lines = [
        f"# Review: {_inline(review.paper_title)}",
        "",
        f"Source: {_inline(paper.source)}, {paper.page_count} pages. Model: {result.model}.",
        "",
        f"{total - len(unsupported)} of {total} points have a quote that was found in the paper. "
        "A matching quote shows where a point comes from, not that the point is right. "
        "What was read from a figure is not checked, so compare it with the figure yourself.",
        "",
        f"Pages examined as images for figures and tables: {_pages(figures.shown)}.",
    ]
    if figures.left_out:
        lines += [
            "",
            f"Pages with figures or tables left out for size: {_pages(figures.left_out)}.",
        ]
    if paper.pages_without_text:
        lines += [
            "",
            f"No text could be read from these pages: {_pages(paper.pages_without_text)}.",
        ]

    for section, heading in HEADINGS.items():
        lines += ["", f"## {heading}", ""]
        points = checked.supported(section)
        if not points:
            lines.append("None.")
        for point in points:
            lines += _render_point(point)

    recommendation = review.recommendation
    lines += [
        "",
        "## Recommendation",
        "",
        f"**{recommendation.decision.replace('_', ' ').capitalize()}** "
        f"(confidence: {recommendation.confidence})",
        "",
        _inline(recommendation.rationale),
    ]
    if unsupported:
        lines += [
            "",
            "## Unsupported points",
            "",
            "No quote for these points was found in the paper, so do not rely on them. "
            "The recommendation may have taken them into account.",
            "",
        ]
        for section, point in unsupported:
            lines += _render_point(point, prefix=f"{HEADINGS[section]}: ")
    return "\n".join(lines) + "\n"


def _render_point(checked: CheckedPoint, prefix: str = "") -> list[str]:
    point = checked.point
    labels = [
        getattr(point, "severity", None),
        getattr(point, "result", None),
        BASIS_LABELS.get(point.basis),
    ]
    suffix = ", ".join(label for label in labels if label)
    heading = f"- **{prefix}{_inline(point.title)}**" + (f" ({suffix})" if suffix else "")
    lines = [heading, f"  {_inline(point.explanation)}"]
    for quote in checked.quotes:
        lines.append(f"  - Page {quote.page} [{quote.passage_id}]: “{_inline(quote.quote)}”")
    for figure in checked.figures:
        lines.append(
            f"  - Seen in {_inline(figure.label)}, page {figure.page}: {_inline(figure.reading)}"
        )
    for quote in checked.rejected_quotes:
        lines.append(f"  - Quote not found in the paper: “{_inline(quote)}”")
    for figure in checked.rejected_figures:
        lines.append(
            f"  - Figure not found: {_inline(figure.label)}, page {figure.page}: "
            f"{_inline(figure.reading)}"
        )
    return lines


def _pages(pages: tuple[int, ...]) -> str:
    return ", ".join(map(str, pages)) or "none"


def _inline(text: str) -> str:
    """Keep text from a paper or a model from adding markup of its own."""
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"([\\`*_\[\]<>])", r"\\\1", text)


def to_json(
    checked: CheckedReview, paper: Paper, figures: FigurePages, result: ReviewResult
) -> dict[str, Any]:
    review = checked.review
    return {
        "source": paper.source,
        "page_count": paper.page_count,
        "pages_without_text": list(paper.pages_without_text),
        "pages_examined_as_images": list(figures.shown),
        "figure_pages_left_out": list(figures.left_out),
        "model": result.model,
        "paper_title": review.paper_title,
        **{
            section: [_point_to_json(point) for point in points]
            for section, points in checked.sections.items()
        },
        "recommendation": review.recommendation.model_dump(),
    }


def _point_to_json(checked: CheckedPoint) -> dict[str, Any]:
    return {
        **checked.point.model_dump(exclude={"evidence", "figures"}),
        "supported": checked.supported,
        "evidence": [
            {"passage_id": quote.passage_id, "page": quote.page, "quote": quote.quote}
            for quote in checked.quotes
        ],
        "rejected_quotes": list(checked.rejected_quotes),
        "figures": [figure.model_dump() for figure in checked.figures],
        "rejected_figures": [figure.model_dump() for figure in checked.rejected_figures],
    }
