"""A cut critique's summary named a mistake, the reply written from the summary set rules on other frames only, and the
reply asked again from the mistakes alone did the same: the call log then showed the mistakes-alone request beside the
first reply, so a reader of the log judged the wrong pair. Made data: an invented two-frame batch and an invented rule."""

from langchain_core.messages import AIMessage

from support import fakes
from support import fixtures as fx
from support import frame_batch_fixtures
from support import harness

from services import call_log_service

RULE = {"name": "A label nobody quoted",
        "what_it_is": "the frame's top label is read but not quoted in the outline.",
        "how_to_avoid": "quote every label you read on the frame.",
        "frames": [1]}


def test_the_call_log_pairs_the_kept_reply_with_the_request_it_answered_defect():
    group = fakes.frame_notes(batch_summary=frame_batch_fixtures.BATCH_SUMMARY, atmosphere=frame_batch_fixtures.ATMOSPHERE,
                              frames=[{**frame_batch_fixtures.RECORD, "frame": 0}, {**frame_batch_fixtures.RECORD, "frame": 1}])
    settled = AIMessage(content="## MISTAKES FOUND\nAn arrow kept from the frame before: frame 0\n\n## REJECTED\n"
                                "frame 1: the outline is whole\n\n## NOT CHECKED YET\nNone")
    script = (group, fakes.cut_off("frame 0 checked, frame 1 checked. " * 20), settled, fakes.critique([RULE]),
              fakes.critique([RULE]), fakes.nothing_open())
    ctx = frame_batch_fixtures.load_run_context(fakes.scripted(*script), count=2)
    with fx.critique_switches(is_critique_on=True, is_critique_repair_on=False), fx.max_attempts(1):
        frame_batch_fixtures.run_frames_processing(ctx, ["frame-000", "frame-001"], frames_per_call=2)
    path = call_log_service.build_call_log_path(ctx.paths, "frames-000-001-critique")
    harness.check("the critique's call log is on disk", path.is_file(), str(path))
    human = str(call_log_service.read_call_log(path)["request"]["human"]) if path.is_file() else ""
    harness.check("it holds the summary's request, the one the kept reply answered",
                  "frame 1: the outline is whole" in human and "found the mistakes below" not in human, human[-400:])
