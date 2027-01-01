import io

from conftest import write_pdf
from PIL import Image
from reportlab.pdfgen import canvas

from paper_review.figures import LONG_EDGE_PIXELS, render_figure_pages


def test_pages_with_captions_are_rendered(tmp_path):
    pages = [
        "As Fig. 2 shows, captions are not the same as mentions.",
        "Fig. 2. A caption.",
        "Table 1. Another caption.",
        "Nothing to see.",
        "Supplementary Figure S3: more.",
    ]
    figures = render_figure_pages(write_pdf(tmp_path / "paper.pdf", pages))

    assert figures.shown == (2, 3, 5)
    image = Image.open(io.BytesIO(figures.images[0].jpeg))
    assert image.format == "JPEG"
    assert max(image.size) == LONG_EDGE_PIXELS


def test_large_image_without_caption_is_rendered_but_a_logo_is_not(tmp_path):
    picture = tmp_path / "picture.png"
    Image.new("RGB", (50, 50), "red").save(picture)
    path = tmp_path / "paper.pdf"
    pdf = canvas.Canvas(str(path))
    pdf.drawImage(str(picture), 50, 50, 30, 30)
    pdf.showPage()
    pdf.drawImage(str(picture), 50, 50, 400, 400)
    pdf.showPage()
    pdf.save()

    assert render_figure_pages(path).shown == (2,)


def test_pages_over_the_size_limit_are_reported(tmp_path):
    path = write_pdf(tmp_path / "paper.pdf", ["Fig. 1. One.", "Fig. 2. Two."])
    one_page = len(render_figure_pages(path).images[0].jpeg)

    figures = render_figure_pages(path, max_total_bytes=one_page)

    assert figures.shown == (1,)
    assert figures.left_out == (2,)
