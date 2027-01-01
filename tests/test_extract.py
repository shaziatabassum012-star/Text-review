import pytest
from conftest import PAGES, write_pdf
from reportlab.lib.pdfencrypt import StandardEncryption

from paper_review.extract import MAX_WORDS, ExtractionError, extract_paper, split_passages


def test_passages_carry_their_page(paper_pdf):
    paper = extract_paper(paper_pdf)

    assert paper.page_count == 2
    assert paper.passages[0].id == "p1-1"
    result = next(p for p in paper.passages if "Mean height was 4.2 cm" in p.text)
    assert result.page == 2
    assert result.id.startswith("p2-")


def test_splitting_keeps_every_word_and_limits_length():
    text = "\n".join(f"word{i} and some more words on this line" for i in range(100))

    chunks = split_passages(text)

    assert " ".join(chunks).split() == text.split()
    assert all(len(chunk.split()) < MAX_WORDS + 10 for chunk in chunks)


def test_words_split_across_lines_are_rejoined():
    assert split_passages("a random-\nised trial of COVID-\n19") == [
        "a randomised trial of COVID- 19"
    ]


def test_scan_is_reported(tmp_path):
    with pytest.raises(ExtractionError, match="OCR"):
        extract_paper(write_pdf(tmp_path / "scan.pdf", ["."]))


def test_password_is_reported(tmp_path):
    path = write_pdf(tmp_path / "locked.pdf", PAGES, encrypt=StandardEncryption("secret"))
    with pytest.raises(ExtractionError, match="password"):
        extract_paper(path)


def test_file_that_is_not_a_pdf_is_reported(tmp_path):
    path = tmp_path / "notes.pdf"
    path.write_text("not a pdf")
    with pytest.raises(ExtractionError, match="as a PDF"):
        extract_paper(path)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(ExtractionError, match="Could not open"):
        extract_paper(tmp_path / "missing.pdf")
