"""A placed cut narrower than a code line it holds, both its side edges through that line, judged by the real
section-image check (DEFECTS 774). Made data: an invented AcmeSync command."""

from support import fixtures as fx
from support import harness

from models.validation_report import ValidationReport
from services import document_file_service
from validators import document_validator


def test_a_cut_narrower_than_its_line_names_both_edges_defect():
    # The defect: the refusal named only the left edge, so the worker moved it and was refused again for the right.
    # The fix: the refusal names every side an edge runs through the line at.
    paths = fx.make_paths()
    # Each edge stands in the gap between two words of the one line, so no word is crossed and the line is cut twice
    words = [{"text": "acmesync", "box": [100, 200, 200, 214], "block": 1, "line": 1},
             {"text": "gateway", "box": [210, 200, 300, 214], "block": 1, "line": 1},
             {"text": "restart", "box": [310, 200, 400, 214], "block": 1, "line": 1},
             {"text": "--force", "box": [410, 200, 500, 214], "block": 1, "line": 1}]
    document_file_service.write_image_store(paths, {
        "looks": {"frame-012": {"width": 960, "height": 540, "words": words}},
        "cuts": {"cut-004": {"frame": "frame-012", "lookRect": [205, 180, 405, 340]}}})
    report = ValidationReport(subject="heading-002-1")
    document_validator._check_text_cut_off(paths, "heading-002-1", {"images": [{"cut": "cut-004"}]}, report)
    details = [finding.detail for finding in report.findings if finding.code == "DOCUMENT_IMAGE_TEXT_CUT_OFF"]
    harness.check("the refusal names both edges", any("left, right edge" in detail for detail in details), str(details))
