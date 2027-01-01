"""End to end, with a stand-in for Claude."""

import json

import pytest
from sample import REVIEW

from paper_review import cli
from paper_review.reviewer import ReviewError, ReviewResult
from paper_review.schema import Review


@pytest.fixture
def calls(monkeypatch):
    """Record which route was used and answer with the sample review."""
    used = []

    def route(name):
        def review(paper, figures, model):
            used.append((name, figures.shown))
            return ReviewResult(Review.model_validate(REVIEW), "fake-model", 10, 5)

        return review

    monkeypatch.setattr(cli, "review_with_claude_code", route("plan"))
    monkeypatch.setattr(cli, "review_with_api", route("api"))
    return used


def test_markdown_review(paper_pdf, calls, capsys):
    assert cli.main([str(paper_pdf)]) == 0

    assert calls == [("plan", (2,))]
    main_part, unsupported = capsys.readouterr().out.split("## Unsupported points")
    assert "2 of 3 points" in main_part
    assert "for figures and tables: 2." in main_part
    assert "Page 2 [p2-1]: “Mean height was 4.2 cm under blue light”" in main_part
    assert "Seen in Figure 1, page 2: The bars do not overlap." in main_part
    assert "Figure not found: Figure 7" in main_part
    assert "Not randomised** (major, reviewer's inference)" in main_part
    assert r"\<seedling\>" in main_part
    assert "Invented problem" not in main_part
    assert "Invented problem" in unsupported


def test_json_review_written_to_file(paper_pdf, calls, tmp_path):
    output = tmp_path / "review.json"

    assert cli.main([str(paper_pdf), "--api", "--format", "json", "-o", str(output)]) == 0

    assert calls == [("api", (2,))]
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["pages_examined_as_images"] == [2]
    assert data["summary"][0]["evidence"][0]["page"] == 2
    assert [figure["label"] for figure in data["summary"][0]["figures"]] == ["Figure 1"]
    assert [point["supported"] for point in data["weaknesses"]] == [True, False]


def test_failed_review_is_reported(paper_pdf, monkeypatch, capsys):
    def fail(*_):
        raise ReviewError("no answer")

    monkeypatch.setattr(cli, "review_with_claude_code", fail)
    assert cli.main([str(paper_pdf)]) == 1
    captured = capsys.readouterr()
    assert "Error: no answer" in captured.err
    assert captured.out == ""


def test_extract_only_sends_nothing(paper_pdf, calls, capsys):
    assert cli.main([str(paper_pdf), "--extract-only"]) == 0
    assert capsys.readouterr().out.startswith("[p1-1] ")
    assert calls == []
