"""Command line entry point."""

import argparse
import json
import sys
from pathlib import Path

from paper_review.claude_api import review_with_api
from paper_review.claude_code import review_with_claude_code
from paper_review.extract import ExtractionError, extract_paper
from paper_review.figures import render_figure_pages
from paper_review.render import render_markdown, to_json
from paper_review.reviewer import DEFAULT_MODEL, ReviewError
from paper_review.verify import check_review


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        paper = extract_paper(args.pdf)
        figures = render_figure_pages(args.pdf)
        pages = ", ".join(map(str, figures.shown)) or "none"
        _log(f"Read {paper.page_count} pages. Pages with figures or tables: {pages}.")
        if figures.left_out:
            _log(f"Too large to include: pages {', '.join(map(str, figures.left_out))}.")
        if args.extract_only:
            text = "\n\n".join(f"[{passage.id}] {passage.text}" for passage in paper.passages)
            _write(text + "\n", args.output)
            return 0

        review_with = review_with_api if args.api else review_with_claude_code
        payer = "your API key" if args.api else "your Claude plan, through Claude Code"
        _log(f"Asking {args.model} for a review, using {payer}. This can take several minutes.")
        result = review_with(paper, figures, args.model)
        _log(f"Used {result.input_tokens} input and {result.output_tokens} output tokens.")

        checked = check_review(result.review, paper, figures)
        if args.format == "json":
            data = to_json(checked, paper, figures, result)
            text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        else:
            text = render_markdown(checked, paper, figures, result)
        _write(text, args.output)
    except (ExtractionError, ReviewError, OSError) as error:
        return _fail(str(error))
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
        "--api",
        action="store_true",
        help="use the Claude API with your API key instead of your Claude plan",
    )
    parser.add_argument(
        "--extract-only",
        action="store_true",
        help="print the numbered passages and stop; nothing is sent",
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
