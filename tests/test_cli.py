"""End to end, with a stand-in for the Claude API."""

import json
from types import SimpleNamespace

import pytest

from paper_review import cli
from paper_review.schema import Review

REVIEW = {
    "paper_title": "Effect of blue light on <seedling> height",
    "summary": [
        {
            "title": "Shorter under blue light",
            "explanation": "Seedlings grew less under blue light.",
            "basis": "stated",
            "evidence": [
                {"passage_id": "p2-1", "quote": "Mean height was 4.2 cm under blue light"}
            ],
        }
    ],
    "strengths": [],
    "weaknesses": [
        {
            "title": "Not randomised",
            "explanation": "Tray position may affect growth.",
            "basis": "inferred",
            "severity": "major",
            "evidence": [{"passage_id": "p1-1", "quote": "blue or white light by tray position"}],
        },
        {
            "title": "Invented problem",
            "explanation": "This is not in the paper.",
            "basis": "stated",
            "severity": "minor",
            "evidence": [{"passage_id": "p1-1", "quote": "seedlings were grown on the moon"}],
        },
    ],
    "methods_checks": [],
    "statistics_checks": [],
    "recommendation": {
        "decision": "major_revision",
        "confidence": "medium",
        "rationale": "See above.",
    },
}


class FakeClient:
    """Answers the one call the app makes and records what was sent."""

    api_key = "test"

    def __init__(self, texts, stop_reason="end_turn"):
        self.beta = SimpleNamespace(messages=self)
        self.request = None
        self._message = SimpleNamespace(
            stop_reason=stop_reason,
            model="fake-model",
            content=[SimpleNamespace(type="text", text=text) for text in texts],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )

    def stream(self, **request):
        self.request = request
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def get_final_message(self):
        return self._message


@pytest.fixture
def use_client(monkeypatch):
    def use(client):
        monkeypatch.setattr(cli.anthropic, "Anthropic", lambda: client)
        return client

    return use


def test_markdown_review(paper_pdf, use_client, capsys):
    client = use_client(FakeClient([json.dumps(REVIEW)]))

    assert cli.main([str(paper_pdf)]) == 0

    assert "[p1-1]" in client.request["messages"][0]["content"]
    main_part, unsupported = capsys.readouterr().out.split("## Unsupported points")
    assert "2 of 3 points" in main_part
    assert "Page 2 [p2-1]: “Mean height was 4.2 cm under blue light”" in main_part
    assert "Not randomised** (major, reviewer's inference)" in main_part
    assert r"\<seedling\>" in main_part
    assert "Invented problem" not in main_part
    assert "Invented problem" in unsupported


def test_json_review_written_to_file(paper_pdf, use_client, tmp_path):
    use_client(FakeClient([json.dumps(REVIEW)]))
    output = tmp_path / "review.json"

    assert cli.main([str(paper_pdf), "--format", "json", "-o", str(output)]) == 0

    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["summary"][0]["evidence"][0]["page"] == 2
    assert [point["supported"] for point in data["weaknesses"]] == [True, False]


@pytest.mark.parametrize("split", [True, False])
def test_review_from_a_fallback_model(paper_pdf, use_client, split):
    text = json.dumps(REVIEW)
    use_client(FakeClient([text[:50], text[50:]] if split else [text[:50], text]))
    assert cli.main([str(paper_pdf)]) == 0


@pytest.mark.parametrize(
    ("texts", "stop_reason", "message"),
    [
        ([], "refusal", "declined"),
        (["{"], "max_tokens", "cut off"),
        (["{}"], "end_turn", "did not match"),
        ([], "end_turn", "did not match"),
    ],
)
def test_unusable_answers_are_reported(paper_pdf, use_client, capsys, texts, stop_reason, message):
    use_client(FakeClient(texts, stop_reason))
    assert cli.main([str(paper_pdf)]) == 1
    captured = capsys.readouterr()
    assert message in captured.err
    assert captured.out == ""


def test_missing_credentials_are_explained(paper_pdf, use_client, capsys):
    client = use_client(FakeClient([]))
    client.api_key = client.auth_token = client.credentials = None
    assert cli.main([str(paper_pdf)]) == 1
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert client.request is None


def test_extract_only_sends_nothing(paper_pdf, use_client, capsys):
    client = use_client(FakeClient([]))
    assert cli.main([str(paper_pdf), "--extract-only"]) == 0
    assert capsys.readouterr().out.startswith("[p1-1] ")
    assert client.request is None


def test_sample_review_matches_the_schema():
    Review.model_validate(REVIEW)
