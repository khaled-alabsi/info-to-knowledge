"""A batch's answer that left a frame out was asked to go on, and the continuation was cut at the output limit; the
merged answer kept the first call's normal stop, so the cut batch was accepted. Made data: an invented two-frame batch,
the first answer writing frame 0 and the account, the continuation writing frame 1 and cut at the limit."""

import json

from langchain_core.messages import AIMessage

from support import fakes
from support import fixtures as fx
from support import frame_batch_fixtures
from support import harness

SECOND_FACT = "Two thirds fear their bills"


def _build_cut_continuation() -> AIMessage:
    second = dict(frame_batch_fixtures.RECORD, frame=1, facts=[SECOND_FACT])
    message = fakes.frame_notes(frames=[second])
    message.response_metadata["done_reason"] = "length"

    return message


def test_a_continuation_cut_at_the_limit_refuses_the_batch_defect():
    first = fakes.frame_notes(frames=[dict(frame_batch_fixtures.RECORD, frame=0)],
                              batch_summary=frame_batch_fixtures.SUMMARY,
                              atmosphere="calm")
    whole = fakes.frame_notes(frames=[dict(frame_batch_fixtures.RECORD, frame=0),
                                      dict(frame_batch_fixtures.RECORD, frame=1, facts=[SECOND_FACT])],
                              batch_summary=frame_batch_fixtures.SUMMARY,
                              atmosphere="calm")
    ctx = frame_batch_fixtures.load_run_context(fakes.scripted(first, _build_cut_continuation(), whole, whole), count=2)
    with fx.critique_switches(is_critique_on=False):
        frame_batch_fixtures.run_frames_processing(ctx, ["frame-000", "frame-001"], frames_per_call=2)
    first_attempt = ctx.run_dir / "frames_processing" / "frames-000-001" / "attempt-1" / "validation.json"
    harness.check("the batch's first attempt is on disk", first_attempt.is_file(), str(first_attempt))
    report = json.loads(first_attempt.read_text(encoding="utf-8")) if first_attempt.is_file() else {}
    code_set = {finding.get("code") for finding in report.get("findings") or []}
    harness.check("it is refused as cut at the output limit", "RESPONSE_CUT_AT_LIMIT" in code_set, str(report)[:800])
