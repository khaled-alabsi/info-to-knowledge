"""A paused run whose control file is damaged by hand (cut JSON): the next model call read it as "no signal" and was
sent. Made data through the real path: the run's real `control.json` written by `request`, then cut as a hand edit
would cut it, and a call through `chain_runner`, the one module every model call passes; only the clock is faked, so
the test waits for nothing."""

import tempfile
from pathlib import Path
from types import SimpleNamespace

from support import harness

from chains import chain_runner
from services import call_record_service
from services import control_signal_service


class _PauseWatchingModel:
    """A model that records, at each call, whether the run's pause still stood on disk."""

    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.calls_while_held = []

    def invoke(self, messages, **kwargs):
        control_file = self.run_dir / control_signal_service.CONTROL_FILE
        self.calls_while_held.append(control_file.is_file())

        return SimpleNamespace(content="ok", response_metadata={}, additional_kwargs={}, usage_metadata=None)


def test_a_model_call_is_not_sent_while_a_damaged_control_file_stands_in_a_pause_defect():
    # The call went out as soon as the paused run's control file was damaged; it now waits until the file is gone
    run_dir = Path(tempfile.mkdtemp())
    control_signal_service.request(run_dir, control_signal_service.PAUSE, by="ui")
    control_file = run_dir / control_signal_service.CONTROL_FILE
    model = _PauseWatchingModel(run_dir)
    polls = []

    def _damage_then_clear(seconds: float) -> None:
        polls.append(len(model.calls_while_held))
        if len(polls) == 1:
            control_file.write_text(control_file.read_text(encoding="utf-8")[:12], encoding="utf-8")
        if len(polls) == 3:
            control_signal_service.clear(run_dir)

    previous_sleep = control_signal_service.time.sleep
    control_signal_service.time.sleep = _damage_then_clear
    call_record_service.set_place(run_dir=run_dir, phase="frames_processing", slug="frames-000-003-critique")
    try:
        chain_runner.invoke_reply(model, [])
    finally:
        control_signal_service.time.sleep = previous_sleep
        call_record_service.clear_place()
    harness.check("the call waited through the damaged file and was sent only once the pause was cleared",
                  polls == [0, 0, 0] and model.calls_while_held == [False],
                  f"polls={polls} calls={model.calls_while_held}")
