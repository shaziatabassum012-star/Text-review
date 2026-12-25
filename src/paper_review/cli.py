"""Command line entry point."""

import argparse
import json
import sys
from pathlib import Path

import anthropic

from paper_review.extract import ExtractionError, extract_paper
from paper_review.render import render_markdown, to_json
from paper_review.reviewer import DEFAULT_MODEL, ReviewError, review_paper
from paper_review.verify import check_review

NO_CREDENTIALS = (
    "No Claude API credentials found. Set ANTHROPIC_API_KEY or run `ant auth login`; "
    "see the README."
)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        paper = extract_paper(args.pdf)
        if args.extract_only:
            text = "\n\n".join(f"[{passage.id}] {passage.text}" for passage in paper.passages)
            _write(text + "\n", args.output)
            return 0

        client = anthropic.Anthropic()
        if not (client.api_key or client.auth_token or client.credentials):
            return _fail(NO_CREDENTIALS)

        _log(f"Read {paper.page_count} pages, {len(paper.passages)} passages.")
        _log(f"Sending the text to {args.model}. This can take a few minutes.")
        result = review_paper(paper, client, args.model)
        _log(f"Used {result.input_tokens} input and {result.output_tokens} output tokens.")

        checked = check_review(result.review, paper)
        if args.format == "json":
            text = json.dumps(to_json(checked, paper, result), indent=2, ensure_ascii=False) + "\n"
        else:
            text = render_markdown(checked, paper, result)
        _write(text, args.output)
    except (ExtractionError, ReviewError) as error:
        return _fail(str(error))
    except (anthropic.AuthenticationError, anthropic.CredentialsError) as error:
        return _fail(f"The Claude API credentials were not accepted: {error}")
    except anthropic.RateLimitError:
        return _fail("The Claude API rate limit was reached. Wait a minute and try again.")
    except anthropic.APIStatusError as error:
        return _fail(f"The Claude API returned an error ({error.status_code}): {error.message}")
    except anthropic.APIConnectionError:
        return _fail("Could not reach the Claude API. Check your connection.")
    except OSError as error:
        return _fail(f"Could not write {args.output}: {error.strerror or error}")
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="paper-review",
        description="Review a scientific paper, with every point tied to a passage in it.",
    )
    parser.add_argument("pdf", type=Path, help="the paper, as a PDF")
    parser.add_argument("-o", "--output", type=Path, help="file to write (default: the terminal)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument(
        "--model", default=DEFAULT_MODEL, help="Claude model (default: %(default)s)"
    )
    parser.add_argument(
        "--extract-only",
        action="store_true",
        help="print the numbered passages and stop; nothing is sent and no key is needed",
    )
    return parser.parse_args(argv)


def _write(text: str, output: Path | None) -> None:
    if output:
        output.write_text(text, encoding="utf-8")
        _log(f"Wrote {output}")
    else:
        sys.stdout.write(text)


def _log(message: str) -> None:
    print(message, file=sys.stderr)


def _fail(message: str) -> int:
    print(f"Error: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
