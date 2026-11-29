"""A two-frame batch run through phase 3 with its critique and its fix from the critique, the fix refused on its one
attempt, then the Frames card's batch table read from the run's own logs: the blocked fix reads as a plain sentence,
as every other step's result does (DEFECTS 754). Made data: the fixture's invented frames and notes."""

import shutil
import tempfile
from pathlib import Path

from langchain_core.messages import AIMessage

from support import fakes
from support import fixtures as fx
from support import frame_batch_fixtures
from support import harness

from services import batch_history_service

_RULE = {"name": "A limit said and never written", "what_it_is": "a limit the speaker states is left out.",
         "how_to_avoid": "write each limit said as a fact.", "frames": [0],
         "where": ["frame 0: `## Facts` lacks the limit the speaker states"]}


def _list_run_batches(run_dir: Path) -> list[dict]:
    """The batch table of a run folder whose one log folder is `run_dir`, as the page reads it."""

    folder = Path(tempfile.mkdtemp()) / "AcmeSync-gateway-review"
    shutil.copytree(src=run_dir, dst=folder / "logs" / "2026-01-01_10-00")

    return batch_history_service.list_batches(folder)


def test_a_fix_refused_on_every_attempt_reads_as_the_run_stopping_in_the_batch_table_defect():
    # The defect: the table's result cell for a refused fix from the critique showed "second pass blocked", the
    # console's words. The fix: it reads "rejected on every attempt: the run stopped there", as a refused critique does.
    group = frame_batch_fixtures.build_group({**frame_batch_fixtures.FRAME, "frame": 0},
                                             {**frame_batch_fixtures.FRAME, "frame": 1})
    unreadable = AIMessage(content="I looked at both frames again.", name=fakes.SECOND_PASS_NAME,
                           response_metadata={"done_reason": "stop"})
    model = fakes.scripted(group, fakes.critique([_RULE]), unreadable, unreadable, fakes.nothing_open())
    ctx = frame_batch_fixtures.load_run_context(model, count=2)
    with fx.critique_switches(), fx.max_attempts(1):
        frame_batch_fixtures.run_frames_processing(ctx, ["frame-000", "frame-001"], frames_per_call=2)
    fix_rows = [batch for batch in _list_run_batches(ctx.run_dir) if batch["step"] == "fix from critique"]
    harness.check("the batch table lists the fix from the critique", len(fix_rows) == 1, str(fix_rows))
    harness.check("its result says the run stopped there",
                  [row["status"] for row in fix_rows] == ["rejected on every attempt: the run stopped there"],
                  str(fix_rows))
