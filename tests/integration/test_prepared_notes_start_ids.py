"""An audio recording's prepared notes, rendered by the real notes renderer phase 4's `read_notes` shows, then listed as
the ids a chapter's headings may start at (DEFECTS 766). Made data: an invented sprint planning's two prepared items,
invented names."""

from support import fixtures as fx
from support import harness

from models.write_reading_context import WriteReadingContext
from services import write_reading_service
from utils import document_plan_utils
from utils import meeting_notes_utils

_ENTRIES = [
    {"id": "P2.1.1", "kind": "prepared", "start": 4.0, "end": 9.0, "paragraphs": ["S0001", "S0002"],
     "text": "What was said: Jonas showed the AcmeSync export", "item": "Export", "step": "Items"},
    {"id": "P2.1.2", "kind": "prepared", "start": 12.0, "end": 12.0, "paragraphs": ["S0003"],
     "text": "What was decided: the export ships on Friday", "item": "Export", "step": "Items"},
]
_INTEGRATION = {"entries": _ENTRIES, "frames": [], "unreadSpeech": [], "batchSummaries": [],
                "prepared": [{"start": 4.0, "step": "Items", "title": "Export", "entries": _ENTRIES}]}


def test_a_chapter_s_start_ids_name_the_prepared_notes_the_notes_print_defect():
    # The defect: the heading start list knew frame notes and speech lines only, so the prepared notes the chapter's
    # notes print, which the table of contents accepts as starts, were never offered. The fix: one id pattern.
    sections = meeting_notes_utils.list_note_sections(_INTEGRATION)
    context = WriteReadingContext(paths=fx.make_paths(), moments=[], point_starts=[0.0], frame_items={},
                                  frame_records={}, read_chars=4000, notes_chars=4000, read_budget=10,
                                  note_sections=sections)
    ids = write_reading_service.list_chapter_ids(context, 1)
    owners = document_plan_utils.map_start_owners(_ENTRIES)
    harness.check("both prepared notes are offered as starts", {"P2.1.1", "P2.1.2"} <= set(ids), f"{ids} {sections}")
    harness.check("each offered prepared note is a start the table of contents accepts",
                  all(entry_id in owners for entry_id in ids if entry_id.startswith("P")), str(ids))
