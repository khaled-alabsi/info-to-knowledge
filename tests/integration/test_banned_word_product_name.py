"""An executive summary named a product written in capitals with its version (here the made-up "FRAME 7.x" of
AcmeSync), and the document check refused it twice as the recording's frame, the second time with the name in a
double-backtick code mark. Made-up summary text, run through the real document check: the product's name passes in
prose and in code marks, a sentence pointing at the recording's still is still refused (DEFECTS 736)."""

from support import harness
from models.validation_report import ValidationReport
from validators import document_validator

SUMMARY = """## Executive summary

The Gateway team chooses between a cleaned-up template and AcmeSync's FRAME 7.x compatible approach. [T0012]
Jonas favours the ``FRAME 7.x`` route, since it keeps the existing login. [T0015]
"""


def _banned_findings(text: str) -> list:
    report = ValidationReport(subject="executive-summary-draft")
    document_validator.check_text(report, "executive-summary-draft", text)
    return [finding.detail for finding in report.findings if finding.code == "DOCUMENT_BANNED_PHRASE"]


def test_a_product_named_frame_passes_the_document_check_defect():
    # "FRAME 7.x" in prose and in a double-backtick code mark was refused as the recording's frame
    findings = _banned_findings(SUMMARY)
    harness.check("the product's name passes", findings == [], str(findings)[:300])
    harness.check("a sentence pointing at the recording's still is still refused",
                  _banned_findings(SUMMARY.replace("Jonas favours", "Frame 12 shows Jonas favouring")) != [])
