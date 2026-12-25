# Text-review

Give it a scientific paper as a PDF and get back a structured review: summary, strengths,
weaknesses, methods checks, statistics checks and a recommendation. Each point quotes the passage
it rests on, and the app checks that every quote really is in the paper.

This is a first version. Read its reviews as a starting point for your own judgement.

## Install

You need Python 3.10 or newer.

```bash
git clone https://github.com/shaziatabassum012-star/Text-review.git
cd Text-review
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
```

The review is written by Claude, so you also need access to the Claude API, which is billed
separately from a claude.ai subscription:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Never put a key in this repository. It is public.

## Use

```bash
paper-review paper.pdf                         # print the review
paper-review paper.pdf -o paper.review.md      # save it as Markdown
paper-review paper.pdf --format json -o paper.review.json
paper-review paper.pdf --extract-only          # show the numbered passages; sends nothing, needs no key
```

If a review looks odd, run `--extract-only` first to see what text the app got from the PDF.

## How it works

1. `extract.py` reads the PDF and splits each page into numbered passages, such as `p3-2` for the
   second passage on page 3.
2. `reviewer.py` sends the passages to Claude, which answers in the fixed format in `schema.py`.
3. `verify.py` looks up every quote in the paper. Differences in spacing, hyphens and quote marks
   are ignored; a changed word, number, sign or comparison is not.
4. `render.py` writes the review. Points with no matching quote go in a separate
   "Unsupported points" section.

## Limits

- A matching quote shows where a point comes from. It does not show that the point is right.
- Only text is reviewed. Figures are not examined, and tables and equations may be garbled.
- Scanned papers need OCR first.
- The app cannot look up other work, so it does not judge novelty.

## Privacy

The paper's text is sent to the Claude API. The default model, Claude Opus 5.6, requires Anthropic
to retain data for 30 days. If a safety filter declines a paper, which can happen with biology, the
API may retry it on another Claude model. Check that you are allowed to share an unpublished
manuscript before you review it. PDFs and files named `*.review.md` or `*.review.json` are ignored
by git, so they are not committed by accident.

## Develop

```bash
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

The tests use an invented paper and a stand-in for the Claude API, so they need no key and cost
nothing.
