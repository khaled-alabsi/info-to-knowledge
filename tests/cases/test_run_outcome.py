"""The status a run's record ends with, and the exit code that reports it. Made data: a two-frame run of invented
frames, the phase 3 step answered by a scripted model."""

from support import fakes
from support import frame_batch_fixtures
from support import harness

from cli import run_command
from models import run_job


def test_a_run_drained_between_two_batches_is_recorded_interrupted_defect():
    # The defect: a run drained between two batches of phase 3 was recorded "complete" and exited 0, so `inbox`
    # counted it finished. The fix: it is recorded "interrupted" and exits as a stopped run does.
    ctx = frame_batch_fixtures.load_run_context(fakes.scripted(), count=2)
    code = run_command._record_run_outcome(ctx, {"is_drained": True, "phases": {}, "blocked": []}, 0, False)
    harness.check("the run is recorded interrupted", ctx.store.data.get("status") == "interrupted",
                  str(ctx.store.data.get("status")))
    harness.check("and exits as a stopped run", code == run_job.EXIT_INTERRUPTED, str(code))


def test_a_run_that_ran_to_its_end_is_recorded_complete():
    ctx = frame_batch_fixtures.load_run_context(fakes.scripted(), count=2)
    code = run_command._record_run_outcome(ctx, {"phases": {}, "blocked": []}, 0, False)
    harness.check("the run is recorded complete", ctx.store.data.get("status") == "complete",
                  str(ctx.store.data.get("status")))
    harness.check("and exits 0", code == 0, str(code))
