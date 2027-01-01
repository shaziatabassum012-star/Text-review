"""Get a review from Claude Code, which counts toward the signed-in user's Claude plan."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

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

NOT_INSTALLED = "Claude Code is not installed. See the README, or use --api with a Claude API key."
NOT_SIGNED_IN = "Claude Code is not signed in. Run `claude`, sign in with your plan, and try again."
# Claude Code prefers these over the plan sign-in, which would bill the key instead.
API_KEY_VARIABLES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


def review_with_claude_code(paper: Paper, figures: FigurePages, model: str) -> ReviewResult:
    executable = shutil.which("claude")
    if not executable:
        raise ReviewError(NOT_INSTALLED)

    message = {
        "type": "user",
        "message": {"role": "user", "content": build_content(paper, figures)},
    }
    environment = {k: v for k, v in os.environ.items() if k not in API_KEY_VARIABLES}
    # An empty folder keeps Claude Code away from the files in the current one.
    with tempfile.TemporaryDirectory() as folder:
        prompt_file = Path(folder, "system-prompt.txt")
        prompt_file.write_text(SYSTEM_PROMPT, encoding="utf-8")
        process = subprocess.run(
            _command(executable, prompt_file, model),
            input=json.dumps(message) + "\n",
            capture_output=True,
            encoding="utf-8",
            cwd=folder,
            env=environment,
        )
    return _read_events(process.stdout, process.stderr, model)


def _command(executable: str, prompt_file: Path, model: str) -> list[str]:
    return [
        executable,
        "--print",
        "--input-format=stream-json",
        "--output-format=stream-json",
        "--verbose",  # required by stream-json output
        "--safe-mode",  # ignore the user's own Claude Code customizations
        "--strict-mcp-config",
        "--no-session-persistence",
        "--tools=",  # the reviewer only reads what it is sent
        f"--model={model}",
        "--effort=high",
        f"--system-prompt-file={prompt_file}",
        f"--json-schema={json.dumps(Review.model_json_schema())}",
    ]


def _read_events(stdout: str, stderr: str, model: str) -> ReviewResult:
    result: dict[str, Any] | None = None
    sign_in_failed = False
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "result":
            result = event
        elif event.get("type") == "assistant":
            sign_in_failed |= event.get("error") == "authentication_failed"
            if not event.get("error"):
                model = event.get("message", {}).get("model") or model

    if sign_in_failed:
        raise ReviewError(NOT_SIGNED_IN)
    if result is None:
        raise ReviewError(f"Claude Code stopped without an answer. {stderr.strip()[-500:]}".strip())
    if result.get("is_error"):
        detail = result.get("result") or result.get("subtype")
        raise ReviewError(f"Claude Code could not finish the review: {detail}")
    if "structured_output" not in result:
        raise ReviewError(f"Claude Code returned no review. {result.get('result') or ''}".strip())
    review = parse_review(json.dumps(result["structured_output"]))
    if review is None:
        raise ReviewError(WRONG_FORMAT)

    usage = result.get("usage", {})
    input_tokens = sum(
        usage.get(name) or 0
        for name in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    )
    return ReviewResult(review, model, input_tokens, usage.get("output_tokens") or 0)
