import json
from types import SimpleNamespace

import pytest
from sample import REVIEW

from paper_review import claude_api
from paper_review.extract import extract_paper
from paper_review.reviewer import ReviewError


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
def review(paper_pdf, figures, monkeypatch):
    def run(client):
        monkeypatch.setattr(claude_api.anthropic, "Anthropic", lambda: client)
        return claude_api.review_with_api(extract_paper(paper_pdf), figures, "some-model")

    return run


def test_images_then_text_are_sent(review):
    client = FakeClient([json.dumps(REVIEW)])

    assert review(client).review.recommendation.decision == "major_revision"

    label, image, text = client.request["messages"][0]["content"]
    assert label["text"] == "Image of page 2:"
    assert image["source"]["data"] == "anBlZw=="
    assert "[p1-1]" in text["text"]


@pytest.mark.parametrize("split", [True, False])
def test_review_from_a_fallback_model(review, split):
    text = json.dumps(REVIEW)
    review(FakeClient([text[:50], text[50:]] if split else [text[:50], text]))


@pytest.mark.parametrize(
    ("texts", "stop_reason", "message"),
    [
        ([], "refusal", "declined"),
        (["{"], "max_tokens", "cut off"),
        (["{}"], "end_turn", "did not match"),
        ([], "end_turn", "did not match"),
    ],
)
def test_unusable_answers_are_reported(review, texts, stop_reason, message):
    with pytest.raises(ReviewError, match=message):
        review(FakeClient(texts, stop_reason))


def test_missing_credentials_are_explained(review):
    client = FakeClient([])
    client.api_key = client.auth_token = client.credentials = None
    with pytest.raises(ReviewError, match="ANTHROPIC_API_KEY"):
        review(client)
    assert client.request is None
