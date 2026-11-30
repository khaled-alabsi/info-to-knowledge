"""A frame left out while phase 4 writes the executive summary, after chapter 3 was asked, then chapter 3 reset by the
real reset (DEFECTS 767). The follow-up runs through the real conversation loop and the real `leave_out` tool, the
model scripted; made data: an invented meeting, invented names."""

import functools
import logging
import tempfile
from pathlib import Path

from support import fakes
from support import harness

from models.conversation_limits_spec import ConversationLimitsSpec
from models.illustration_context import IllustrationContext
from models.part_writing_context import PartWritingContext
from models.run_context import RunContext
from models.run_identity import RunIdentity
from models.run_paths import RunPaths
from models.starting_messages_spec import StartingMessagesSpec
from models.write_conversation_state import WriteConversationState
from models.write_reading_context import WriteReadingContext
from models.write_reading_state import WriteReadingState
from services import chapter_reset_service
from services import document_conversation_service
from services import document_file_service
from services import run_paths_service
from services.ignore_list_service import IgnoreList
from services.run_store_service import RunStore

_SUMMARY = {"working_title": "AcmeSync exports move to the Gateway",
            "sentences": ["Jonas showed the AcmeSync export.", "The export moves to the Gateway.",
                          "Who owns the old export is still open."]}
_LIMITS = ConversationLimitsSpec(size_limit_tokens=120_000, window_tokens=163_840, max_output_tokens=32_768,
                                 chars_per_token=3.5, frame_tokens=1_000, max_calls=6, max_attempts=3)


def _build_session(paths: RunPaths) -> WriteConversationState:
    run_dir = paths.repository / "run"
    run_dir.mkdir()
    store = RunStore.create(run_dir / "run.json", RunIdentity(run_id="t", repository=str(paths.repository),
                                                              module="meeting.mp4", output_root=str(paths.output_root)),
                            budgets={}, models=[])
    model = fakes.ScriptedChatModel(script=[
        fakes.tool_call("leave_out", frame="frame-001", reason="The summary's text already says what it shows."),
        fakes.tool_call("submit_executive_summary_draft", **_SUMMARY)], calls=[])
    ctx = RunContext(repository=paths.repository, module="meeting.mp4", paths=paths, store=store, run_dir=run_dir,
                     log=logging.getLogger("test"), ignore=IgnoreList(), model=model)
    # The frame tools stand where chapter 3's follow-up left them
    reading = WriteReadingContext(paths=paths, moments=[], point_starts=[], frame_items={}, frame_records={},
                                  read_chars=4000, notes_chars=400, read_budget=10,
                                  illustration=IllustrationContext(paths=paths, video_path=paths.repository / "meeting.mp4",
                                                                   frames={"frame-001": {"slug": "frame-001", "record": {}}},
                                                                   min_cut_pixels=200, chapter="chapter-03"))
    starting = StartingMessagesSpec(system_text="You write the document of one meeting.", plan_text="The meeting.",
                                    notes=[], done_lines=[], topic_parts_text="", follow_up_text="", findings_text="")

    return WriteConversationState(ctx=ctx, model=model, reading=reading, reading_state=WriteReadingState(),
                                  starting_messages=starting, limits=_LIMITS)


def test_a_frame_the_summary_left_out_survives_a_reset_of_the_chapter_before_it_defect():
    # The defect: the summary's leave_out was filed under chapter 3, so resetting chapter 3 took the summary's decision
    # back. The fix: a follow-up that is no chapter files its frame decisions under no chapter.
    tmp = Path(tempfile.mkdtemp())
    paths = RunPaths(repository=tmp, module="meeting.mp4", output_root_override=tmp / "out")
    run_paths_service.ensure_run_paths(paths)
    # Chapters 1 and 2 were written before chapter 3: the reset counts their headings
    for number in (1, 2):
        document_file_service.write_draft_headings(paths, document_file_service.build_draft_headings_slug(number),
                                                   {"headings": [{"title": f"Gateway step {number}"}]})
    session = _build_session(paths)
    writing = PartWritingContext(ctx=session.ctx, write_part=functools.partial(
        document_conversation_service.write_part_in_conversation, session))
    is_accepted = writing.write_part("executive_summary_draft", "executive-summary-draft",
                                     document_file_service.build_executive_summary_draft_path(paths),
                                     {"slug": "executive-summary-draft", "moments": [], "maxWords": 500})
    chapter_reset_service.reset_from_chapter(paths, 3)
    left_out = document_file_service.read_image_store(paths).get("leftOut") or []
    harness.check("the summary is accepted", is_accepted)
    harness.check("the summary's left-out frame is still recorded after chapter 3's reset",
                  [record["frame"] for record in left_out] == ["frame-001"], str(left_out))
