"""A worker's report written under `# Feedback` in the continuation of a batch's answer never reached the run's
worker-feedback file: only the first reply was read for reports. Made data: an invented two-frame batch, the first
answer writing frame 0 and the account, the continuation writing frame 1 and a report."""

from support import fakes
from support import fixtures as fx
from support import frame_batch_fixtures
from support import harness

from models import output_contract

FEEDBACK = ("\n\n# Feedback\n\n## Kind\nunclear_instruction\n\n## Summary\nthe rule on repeated slides can be read two "
            "ways\n\n## Detail\nIt says outline it whole, and also write only what it adds.")


def test_a_report_in_the_continuation_reaches_the_feedback_file_defect():
    first = fakes.frame_notes(frames=[dict(frame_batch_fixtures.RECORD, frame=0)],
                              batch_summary=frame_batch_fixtures.BATCH_SUMMARY,
                              atmosphere=frame_batch_fixtures.ATMOSPHERE)
    go_on = fakes.frame_notes(frames=[dict(frame_batch_fixtures.RECORD, frame=1, facts=["Two thirds fear their bills"])])
    go_on = type(go_on)(content=str(go_on.content) + FEEDBACK, response_metadata={"done_reason": "stop"})
    model = fakes.scripted(first, go_on, fakes.nothing_open())
    ctx = frame_batch_fixtures.load_run_context(model, count=2)
    with fx.critique_switches(is_critique_on=False):
        frame_batch_fixtures.run_frames_processing(ctx, ["frame-000", "frame-001"], frames_per_call=2)
    report = ctx.paths.output_root / output_contract.WORKER_FEEDBACK_FILE
    text = report.read_text(encoding="utf-8") if report.is_file() else ""
    harness.check("three calls: the answer, its continuation, the open questions", model.call_count == 3,
                  f"calls={model.call_count}")
    harness.check("the continuation's report is in worker-feedback.md", "read two ways" in text, text[:400])
