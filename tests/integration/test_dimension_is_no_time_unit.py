"""A made chapter section writing "3D" and "2D" over notes that give the numbers 3 and 2 without a unit, judged by the
real section check (DEFECTS 773). Made data: an invented AcmeSync setup."""

from support import fixtures as fx
from support import harness

from models.section_judging_context import SectionJudgingContext
from services import document_file_service
from validators import document_validator

NOTES = ["Step 3 of the AcmeSync setup opens the Gateway's three-dimensional view.",
         "Page 2 shows the Gateway's flat chart."]


def test_a_section_writing_3d_and_2d_is_not_refused_for_a_unit_defect():
    # The defect: a section writing "the 3D view" over notes holding "step 3" was refused as giving 3 days.
    # The fix: a one-letter time unit counts only in lower case, so "3D" and "2D" are read as dimensions.
    paths = fx.make_paths()
    document_file_service.write_section(paths, "heading-003-1",
                                        "The 3D view and the 2D chart show the Gateway. [F3.1, F3.2]\n")
    context = SectionJudgingContext(entry_ids=["F3.1", "F3.2"], note_texts=NOTES)
    judged = document_validator.judge_section(paths, "heading-003-1", context, [])
    codes = [finding.code for finding in judged.findings]
    harness.check("no unit is refused", "DOCUMENT_UNIT_UNSOURCED" not in codes,
                  str([(finding.code, finding.detail) for finding in judged.findings]))
