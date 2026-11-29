"""A batch's critique was cut at the output limit while thinking, and the host failed while the program summarised that
thinking: the error ended the whole run, where any other failed call only rejects its attempt. Made data: an invented
two-frame batch, its critique cut, the summary call failing, the critique's second attempt answering."""

from support import fakes
from support import fixtures as fx
from support import frame_batch_fixtures
from support import harness


def test_a_summary_call_the_host_failed_rejects_only_its_attempt_defect():
    group = fakes.frame_notes(frames=[dict(frame_batch_fixtures.RECORD, frame=0),
                                      dict(frame_batch_fixtures.RECORD, frame=1, facts=["Two thirds fear their bills"])],
                              batch_summary=frame_batch_fixtures.BATCH_SUMMARY,
                              atmosphere=frame_batch_fixtures.ATMOSPHERE)
    script = (group, fakes.cut_off("frame 0 checked, frame 1 next ... " * 20), fakes.host_error("Model unloaded"),
              fakes.critique(), fakes.nothing_open())
    ctx = frame_batch_fixtures.load_run_context(fakes.scripted(*script), count=2)
    error = ""
    state: dict = {}
    with fx.critique_switches(is_critique_on=True, is_critique_repair_on=False), fx.max_attempts(2):
        try:
            state = frame_batch_fixtures.run_frames_processing(ctx, ["frame-000", "frame-001"], frames_per_call=2)
        except RuntimeError as exc:
            error = str(exc)
    harness.check("the run goes on past the failed summary call", error == "", error)
    harness.check("the batch's frames are written", state.get("written") == ["frame-000", "frame-001"],
                  str(state.get("written")))
