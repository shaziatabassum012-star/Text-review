"""Runs a stand-in `claude` program, so the real process handling is tested."""

import json
import sys

import pytest
from sample import REVIEW

from paper_review.claude_code import review_with_claude_code
from paper_review.extract import extract_paper
from paper_review.reviewer import ReviewError

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a Unix script")

FAKE_CLAUDE = """#!{python}
import json, os, sys
record = {{"args": sys.argv[1:], "stdin": sys.stdin.read(), "files": os.listdir(),
          "has_key": "ANTHROPIC_API_KEY" in os.environ}}
open({record!r}, "w").write(json.dumps(record))
print({output!r})
"""
USAGE = {"input_tokens": 3, "cache_creation_input_tokens": 4, "output_tokens": 5}


@pytest.fixture
def run(paper_pdf, figures, tmp_path, monkeypatch):
    def run_with(events):
        record = tmp_path / "record.json"
        program = tmp_path / "claude"
        output = "\n".join(["not json", *map(json.dumps, events)])
        program.write_text(
            FAKE_CLAUDE.format(python=sys.executable, record=str(record), output=output)
        )
        program.chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path))
        monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-be-billed")
        result = review_with_claude_code(extract_paper(paper_pdf), figures, "some-model")
        return result, json.loads(record.read_text())

    return run_with


def test_review_uses_the_plan_and_sends_figures(run):
    result, sent = run(
        [
            {"type": "assistant", "message": {"model": "used-model"}},
            {"type": "result", "is_error": False, "structured_output": REVIEW, "usage": USAGE},
        ]
    )

    assert result.review.recommendation.decision == "major_revision"
    assert (result.model, result.input_tokens, result.output_tokens) == ("used-model", 7, 5)
    assert sent["has_key"] is False
    assert sent["files"] == ["system-prompt.txt"]
    assert "--tools=" in sent["args"]
    content = json.loads(sent["stdin"])["message"]["content"]
    assert [block["type"] for block in content] == ["text", "image", "text"]


@pytest.mark.parametrize(
    ("events", "message"),
    [
        ([], "without an answer"),
        ([{"type": "result", "is_error": True, "result": "usage limit reached"}], "usage limit"),
        ([{"type": "result", "result": "I can't review this."}], "I can't review this"),
        ([{"type": "result", "structured_output": {}}], "did not match"),
        (
            [
                {"type": "assistant", "error": "authentication_failed"},
                {"type": "result", "is_error": True, "result": "Please log in"},
            ],
            "not signed in",
        ),
    ],
)
def test_failures_are_explained(run, events, message):
    with pytest.raises(ReviewError, match=message):
        run(events)


def test_missing_claude_code_is_explained(paper_pdf, figures, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ReviewError, match="not installed"):
        review_with_claude_code(extract_paper(paper_pdf), figures, "some-model")
