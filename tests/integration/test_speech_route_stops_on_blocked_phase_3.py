"""A text-only PDF with figures, resumed after phase 3 blocked: phase 2 hands the graph the update phase 2's
`finish_phase` returns when it closes a blocked phase 3 (`{"phases": {"frames_preparing": "complete"}, "queue": [],
"blocked": [...]}`). The state is built as the graph builds it (`graph_state.new_run_state`, the update's lists added
by the state's own reducers), and both of phase 2's real routes read it: the video route ended the run, the speech
route sent it on to the notes (DEFECTS 750)."""

from operator import add

from support import harness

from graph import graph_state
from graph import routing
from models import output_contract


def _apply(state: dict,
           update: dict) -> dict:
    """The update as LangGraph applies it to `RunState`: `blocked` and `written` added, the rest replaced."""

    merged = dict(state)
    for key, value in update.items():
        merged[key] = add(state[key], value) if key in ("blocked", "written") else (
            {**state[key], **value} if key == "phases" else value)

    return merged


def test_both_phase_2_routes_stop_on_a_blocked_phase_3_defect():
    # The speech route never read `blocked`, so a resumed PDF whose phase 3 blocked went on to phase 3's notes
    # Now it ends the run there, as the video route does
    state = graph_state.new_run_state(output_contract.PHASE_NUMBERS["transcribe"], max(output_contract.PHASE_FILES),
                                      is_audio=True)
    state = _apply(state, {"phases": {"transcribe": "complete"}})
    state = _apply(state, {"phases": {"frames_preparing": "complete"}, "queue": [], "blocked": ["frame-003"]})
    harness.check("the video route ends the run", routing.route_after_frames_preparing(state) == "done",
                  routing.route_after_frames_preparing(state))
    harness.check("the speech route ends it too", routing.route_after_speech_structuring(state) == "done",
                  routing.route_after_speech_structuring(state))
