"""Get a review from the Claude API, billed to an API key."""

import anthropic

from paper_review.extract import Paper
from paper_review.figures import FigurePages
from paper_review.reviewer import (
    SYSTEM_PROMPT,
    WRONG_FORMAT,
    ReviewError,
    ReviewResult,
    build_content,
    parse_review,
)
from paper_review.schema import Review

MAX_OUTPUT_TOKENS = 64_000
NO_CREDENTIALS = (
    "No Claude API credentials found. Set ANTHROPIC_API_KEY or run `ant auth login`, "
    "or leave out --api to use your Claude plan."
)


def review_with_api(paper: Paper, figures: FigurePages, model: str) -> ReviewResult:
    client = anthropic.Anthropic()
    if not (client.api_key or client.auth_token or client.credentials):
        raise ReviewError(NO_CREDENTIALS)
    try:
        message = _request(client, paper, figures, model)
    except (anthropic.AuthenticationError, anthropic.CredentialsError) as error:
        raise ReviewError(f"The Claude API credentials were not accepted: {error}") from error
    except anthropic.RateLimitError as error:
        raise ReviewError(
            "The Claude API rate limit was reached. Wait a minute and try again."
        ) from error
    except anthropic.APIStatusError as error:
        raise ReviewError(
            f"The Claude API returned an error ({error.status_code}): {error.message}"
        ) from error
    except anthropic.APIConnectionError as error:
        raise ReviewError("Could not reach the Claude API. Check your connection.") from error

    if message.stop_reason != "end_turn":
        raise ReviewError(_explain_stop(message.stop_reason))
    texts = [block.text for block in message.content if block.type == "text"]
    # A fallback model can either restart the JSON or continue it in a new block.
    review = parse_review(texts[-1] if texts else "") or parse_review("".join(texts))
    if review is None:
        raise ReviewError(WRONG_FORMAT)
    return ReviewResult(
        review, message.model, message.usage.input_tokens, message.usage.output_tokens
    )


def _request(client: anthropic.Anthropic, paper: Paper, figures: FigurePages, model: str):
    with client.beta.messages.stream(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_content(paper, figures)}],
        thinking={"type": "adaptive"},
        output_config={
            "effort": "high",
            "format": {"type": "json_schema", "schema": anthropic.transform_schema(Review)},
        },
        # Safety filters sometimes decline legitimate biology papers. This lets the API
        # retry such a request on another Claude model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    ) as stream:
        return stream.get_final_message()


def _explain_stop(reason: str | None) -> str:
    return {
        "refusal": "The model declined to review this paper.",
        "max_tokens": "The review was cut off because it grew too long. Try again.",
        "schema_enforcement_failed": WRONG_FORMAT,
        "model_context_window_exceeded": "The paper is too long for the model.",
    }.get(reason or "", f"The model stopped before finishing the review ({reason}).")
