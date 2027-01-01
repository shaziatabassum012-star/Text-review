import pytest

from paper_review.extract import Paper, Passage
from paper_review.figures import FigurePages, PageImage
from paper_review.schema import Evidence, FigureReading, Point, Recommendation, Review
from paper_review.verify import check_review

PAPER = Paper(
    "paper.pdf",
    2,
    (
        Passage("p1-1", 1, "Of 112 patients enrolled in 2010. 15 withdrew before the"),
        Passage(
            "p1-2",
            1,
            "first dose. The well-\u00adknown effect was \ufb01rst seen at \u22120.5 mmol.",
        ),
        Passage(
            "p2-1",
            2,
            "The groups differed (p < 0.05). Of 112 patients enrolled, 9 died. "
            "Figure 12. Deaths by arm. Fig. 3. Dose.",
        ),
    ),
)


FIGURES = FigurePages(images=(PageImage(2, b""),))


def check(quote, passage_id="p1-1", figures=()):
    point = Point(
        title="t",
        explanation="e",
        basis="stated",
        evidence=[Evidence(passage_id=passage_id, quote=quote)],
        figures=list(figures),
    )
    review = Review(
        paper_title="t",
        summary=[point],
        strengths=[],
        weaknesses=[],
        methods_checks=[],
        statistics_checks=[],
        recommendation=Recommendation(decision="accept", confidence="low", rationale="r"),
    )
    return check_review(review, PAPER, FIGURES).sections["summary"][0]


@pytest.mark.parametrize(
    ("quote", "cited", "expected"),
    [
        ("Of 112 patients enrolled", "p1-1", "p1-1"),
        ("Of 112 patients enrolled", "p2-1", "p2-1"),
        ("The groups  differed\n(p<0.05)", "p2-1", "p2-1"),
        ("well-known effect was first seen", "p1-2", "p1-2"),
        ("first seen at -0.5 mmol", "p1-2", "p1-2"),
        ("15 withdrew before the first dose", "p1-1", "p1-1"),
        ("The groups differed", "p1-1", "p2-1"),  # wrong passage cited
        ("The groups differed", "p9-9", "p2-1"),  # passage does not exist
    ],
)
def test_real_quotes_are_found(quote, cited, expected):
    checked = check(quote, cited)
    assert checked.supported
    assert checked.quotes[0].passage_id == expected


@pytest.mark.parametrize(
    "quote",
    [
        "The groups did not differ",
        "The groups differed (p > 0.05)",
        "The groups differed (p < 0.0",
        "12 patients enrolled in 2010",
        "first seen at 0.5 mmol",
        "0.5 mmol. The groups differed",
        "died",
        "",
    ],
)
def test_altered_or_trivial_quotes_are_rejected(quote):
    checked = check(quote)
    assert not checked.supported
    assert checked.rejected_quotes == (quote,)


@pytest.mark.parametrize(
    ("label", "page", "found"),
    [
        ("Fig. 12", 2, True),
        ("Figure 3", 2, True),
        ("Fig 3", 2, True),
        ("Fig. 1", 2, False),  # only Figure 12 is there
        ("Fig. 4", 2, False),
        ("Fig. 3", 1, False),  # page 1 was not shown
        ("", 2, False),
    ],
)
def test_figure_must_be_on_a_page_that_was_shown(label, page, found):
    reading = FigureReading(label=label, page=page, reading="r")
    checked = check("Of 112 patients enrolled", figures=[reading])
    assert bool(checked.figures) is found
    assert bool(checked.rejected_figures) is not found


def test_figure_alone_does_not_support_a_point():
    checked = check(
        "made up words here", figures=[FigureReading(label="Fig. 3", page=2, reading="r")]
    )
    assert not checked.supported
