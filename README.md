# Text-review

Give it a scientific paper as a PDF and get back a structured review: summary, strengths,
weaknesses, methods checks, statistics checks and a recommendation. Each point quotes the passage
it rests on, and the app checks that every quote really is in the paper. The reviewer also looks at
the pages that hold figures and tables.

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

The review is written by Claude. There are two ways to reach it:

**With your Claude plan (the default).** Reviews count toward the usage limits of your Pro, Max,
Ultra or Team plan, with no separate bill. Install
[Claude Code](https://code.claude.com/docs/en/setup), then sign in once:

```bash
claude   # choose your Claude plan when it asks how to sign in, then type /exit
```

**With the Claude API**, which is billed separately. Add `--api` to each command:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Without `--api`, the app ignores any `ANTHROPIC_API_KEY` you have set, so a review is never billed
to it by accident.

Never put a key in this repository. It is public.

## Use

```bash
paper-review paper.pdf                         # print the review
paper-review paper.pdf -o paper.review.md      # save it as Markdown
paper-review paper.pdf --format json -o paper.review.json
paper-review paper.pdf --api                   # use the Claude API instead of your plan
paper-review paper.pdf --extract-only          # show the numbered passages; sends nothing
```

A saved review opens in any text editor. If a review looks odd, run `--extract-only` first to see
what text the app got from the PDF.

## How it works

1. `extract.py` reads the PDF and splits each page into numbered passages, such as `p3-2` for the
   second passage on page 3.
2. `figures.py` finds the pages with figures or tables and renders each one as an image.
3. `reviewer.py` holds the instructions and puts the images and passages together.
   `claude_code.py` or `claude_api.py` sends them to Claude, which answers in the fixed format in
   `schema.py`.
4. `verify.py` looks up every quote in the paper. Differences in spacing, hyphens and quote marks
   are ignored; a changed word, number, sign or comparison is not. It also checks that each figure
   the review mentions is on a page that Claude was shown.
5. `render.py` writes the review. Points with no matching quote go in a separate
   "Unsupported points" section.

## Limits

- A matching quote shows where a point comes from. It does not show that the point is right.
- What Claude reads from a figure is not checked by the app. Compare it with the figure yourself.
- Figure pages are found by their captions and by large images, so a figure with neither is missed.
  In very long papers some pages may not fit. The review lists the pages that were examined and any
  that were left out.
- Equations on pages without a figure or table may be garbled.
- Scanned papers need OCR first.
- The app cannot look up other work, so it does not judge novelty.

## Privacy

The paper's text and its figure pages are sent to Claude. When you use your plan, your plan's
[privacy settings](https://privacy.claude.com) apply. With `--api`, the default model, Claude
Opus 5.6, requires Anthropic to retain data for 30 days. If a safety filter declines a paper, which
can happen with biology, the API may then retry it on another Claude model.

Check that you are allowed to share an unpublished manuscript before you review it. PDFs and files
named `*.review.md` or `*.review.json` are ignored by git, so they are not committed by accident.

## Develop

```bash
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

The tests use an invented paper and a stand-in for Claude, so they need no sign-in and cost nothing.
