"""A made frame of a dense form (twelve drawn field lines) and a placed cut whose left edge crosses them, which the cut
check names as a note. A chapter's check merges each section's image report into the section's, and that into the
chapter's, and the merge kept findings only: the note reached neither the console nor `validation.json` (DEFECTS 746)."""

import cv2
import numpy

from support import fixtures as fx
from support import harness

from models import output_contract
from models.validation_report import ValidationReport
from services import document_file_service
from services import phase_file_service
from validators import document_validator


def test_a_chapter_s_report_keeps_the_note_of_a_cut_whose_edge_crosses_marks_defect():
    # The note of a cut's marked edge was dropped by the two merges of the chapter check
    # Now a merge carries the other report's notes too, so the chapter's report and its validation.json hold it
    paths = fx.make_paths()
    frame = numpy.full((540, 960, 3), 255, numpy.uint8)
    for row in range(12):
        cv2.line(frame, (100, 60 + 35 * row), (700, 60 + 35 * row), (0, 0, 0), 3)
    (paths.output_root / "frames").mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(paths.output_root / "frames" / "frame-017.jpg"), frame)
    phase_file_service.write_phase_file(paths, output_contract.PHASE_NUMBERS["frames_preparing"], {
        "items": [{"slug": "frame-017", "index": 17, "path": "frames/frame-017.jpg"}], "video": {}})
    document_file_service.write_image_store(paths, {
        "looks": {"frame-017": {"width": 960, "height": 540, "words": []}},
        "cuts": {"cut-001": {"frame": "frame-017", "lookRect": [300, 20, 800, 500]}}})
    images = ValidationReport(subject="heading-001-1")
    document_validator._check_text_cut_off(paths, "heading-001-1", {"images": [{"cut": "cut-001"}]}, images)
    part = ValidationReport(subject="heading-001-1")
    part.merge(images)
    chapter = ValidationReport(subject="chapter-01-text")
    chapter.merge(part)
    noted = [note["code"] for note in chapter.as_dict()["notes"]]
    harness.check("the chapter's report holds the cut's marks note", "DOCUMENT_IMAGE_TEXT_CUT_OFF" in noted, str(noted))
    harness.check("and refuses nothing for it", "DOCUMENT_IMAGE_TEXT_CUT_OFF" not in harness.codes(chapter),
                  str(chapter.findings))
