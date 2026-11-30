"""A made review document whose fenced shell block holds a "# install deps" comment, searched with the review's real
`find` tool (DEFECTS 776). Made data: an invented AcmeSync setup page."""

from support import fixtures as fx
from support import harness

from models.review_reading_context import ReviewReadingContext
from models.write_reading_state import WriteReadingState
from services import review_reading_service

DOCUMENT = ("---\ntitle: AcmeSync setup\n---\n\n# Setup\n\n```bash\n# install deps\npip install acmesync\n```\n\n"
            "The Gateway order limit is 50.\n\n## Ordering\n\nJonas raised the order limit to 80.\n")


def test_a_code_comment_is_no_section_heading_for_find_defect():
    # The defect: every document line found after a code block's "# install deps" was labelled as under section
    # "install deps", and the reviewer copied that name into its todo. The fix: a line inside a fence is no heading.
    paths = fx.make_paths()
    document = paths.repository / "working.md"
    document.write_text(DOCUMENT, encoding="utf-8")
    reading = ReviewReadingContext(paths=paths, document_path=document, transcript=[], entries=[], frame_items={},
                                   frame_records={}, read_chars=4000, notes_chars=400, read_budget=10)
    found = review_reading_service.run_read(reading, WriteReadingState(), "find", {"words": "order limit"}).text
    harness.check("each line is named under its real section", 'section "Setup": The Gateway' in found
                  and 'section "Ordering": Jonas' in found and "install deps" not in found, found)
