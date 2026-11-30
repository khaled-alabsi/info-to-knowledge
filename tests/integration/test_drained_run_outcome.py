"""A run drained between two batches of phase 3, through the real steps: the phase 3 step reads the drain signal,
the routing ends the run, and the run command records its outcome (DEFECTS 759). Made data: a two-frame run of invented
frames, the model scripted, the drain signal given as the control file's reader would give it."""

from support import fakes
from support import frame_batch_fixtures
from support import harness

from cli import run_command
from graph import graph_state
from graph import routing
from graph.nodes import process_frames_node
from models import run_job


def test_a_drain_between_batches_ends_the_run_recorded_interrupted_defect():
    # The defect: the drained run reached the end with no block and no failure, and was recorded "complete" with exit
    # 0. The fix: the drain itself is read, the record says "interrupted", and the exit code says stopped.
    model = fakes.scripted()
    ctx = frame_batch_fixtures.load_run_context(model, count=2)
    ctx.control_check = lambda: "drain"
    state = {**graph_state.new_run_state(frame_batch_fixtures.FRAMES_PROCESSING,
                                         frame_batch_fixtures.FRAMES_PROCESSING), "queue": ["frame-000", "frame-001"]}
    state.update(process_frames_node.process_frames_node(state, {"configurable": {"ctx": ctx}}))
    harness.check("the phase ends with no model call", not model.calls, f"{len(model.calls)} calls")
    harness.check("and the run goes to its end", routing.route_after_frames_processing(state) == "done",
                  routing.route_after_frames_processing(state))
    code = run_command._record_run_outcome(ctx, state, 0, False)
    harness.check("the run is recorded interrupted", ctx.store.data.get("status") == "interrupted",
                  str(ctx.store.data.get("status")))
    harness.check("and exits as a stopped run", code == run_job.EXIT_INTERRUPTED, str(code))
