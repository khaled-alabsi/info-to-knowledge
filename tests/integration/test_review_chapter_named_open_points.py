"""A made document whose second chapter section is titled "Open points" like the closing section, read with the
review's real `read_document` tool over made phase 4 section files (DEFECTS 778). Made data: an invented AcmeSync plan."""

from support import fixtures as fx
from support import harness

from models.review_reading_context import ReviewReadingContext
from models.write_reading_state import WriteReadingState
from services import document_file_service
from services import review_reading_service

DOCUMENT = ("---\ntitle: AcmeSync plan\n---\n\n## Plan\n\n### Setup\n\nThe Gateway limit is 50.\n\n### Open points\n\n"
            "Jonas asked about AcmeSync.\n\n## Open points\n\n- The rollout date.\n")


def test_a_section_titled_open_points_is_read_with_its_times_defect():
    # The defect: the chapter section "### Open points" was taken for the closing section, so no section of the
    # document got its "Said between" times. The fix: the closing title is matched as a whole line.
    paths = fx.make_paths()
    document_file_service.write_section(paths, "heading-001-1", "The Gateway limit is 50. [S0001]\n")
    document_file_service.write_section(paths, "heading-002-1", "Jonas asked about AcmeSync. [S0002]\n")
    document = paths.repository / "working.md"
    document.write_text(DOCUMENT, encoding="utf-8")
    transcript = [{"id": "S0001", "start": 10.0, "text": "the limit is fifty"},
                  {"id": "S0002", "start": 70.0, "text": "what about AcmeSync"}]
    reading = ReviewReadingContext(paths=paths, document_path=document, transcript=transcript, entries=transcript,
                                   frame_items={}, frame_records={}, read_chars=4000, notes_chars=400, read_budget=10)
    text = review_reading_service.run_read(reading, WriteReadingState(), "read_document", {"heading": "Setup"}).text
    harness.check("the section is read with the time it was said", "Said between" in text, text[:400])
