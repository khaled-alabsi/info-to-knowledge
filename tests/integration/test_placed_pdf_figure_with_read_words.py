"""A PDF figure placed by the program (its cut stored with no rectangle, as `publication_service` stores it) on a page
whose look holds read words, judged by the real section-image check (DEFECTS 772). Made data: an invented AcmeSync
figure."""

import numpy
from PIL import Image

from support import fixtures as fx
from support import harness

from services import document_file_service
from validators import document_validator


def test_a_placed_pdf_figure_on_a_page_with_read_words_is_judged_defect():
    # The defect: the chapter's image check crashed with a TypeError on a placed PDF figure whose page had read words.
    # The fix: the check of a cut's side edges runs only on a cut that has a rectangle, as its other measures do.
    paths = fx.make_paths()
    placed = paths.output_root / "placed" / "figure-003.png"
    placed.parent.mkdir(parents=True, exist_ok=True)
    picture = numpy.full((300, 400, 3), 255, numpy.uint8)
    picture[100:200, 50:350] = (40, 90, 160)
    Image.fromarray(picture).save(placed)
    words = [{"text": "AcmeSync", "box": [600, 100, 720, 124], "block": 1, "line": 1},
             {"text": "Gateway", "box": [730, 100, 830, 124], "block": 1, "line": 1}]
    document_file_service.write_image_store(paths, {
        "looks": {"figure-003": {"width": 960, "height": 540, "words": words}},
        "cuts": {"placed-figure-003": {"file": "placed/figure-003.png", "frame": "figure-003", "lookRect": None,
                                       "recordingRect": None, "warnings": [], "marks": [], "masks": [],
                                       "isFromRecording": True}}})
    document_file_service.write_section(paths, "heading-003-1",
                                        'The AcmeSync Gateway. [F3.1]\n\n'
                                        '![The Gateway](placed-figure-003 "The Gateway in blue")\n[F3.1]\n')
    report = document_validator.validate_section_images(paths, "heading-003-1")
    codes = [finding.code for finding in report.findings]
    harness.check("the figure's edges are not refused", "DOCUMENT_IMAGE_TEXT_CUT_OFF" not in codes, str(codes))
