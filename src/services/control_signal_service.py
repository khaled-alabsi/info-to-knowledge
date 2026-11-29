# <!-- sync: seed/services.control_signal_service v2 -->
"""`control.json` - how an operator pauses, drains or stops a running graph.

Three signals, honoured at the points a run can wait or end:

  between items    all three  (a graph edge)
  between attempts pause, stop (the attempt loop)
  between a conversation's calls  pause, stop (phases 4 and 5)

`drain` deliberately is NOT honoured between attempts: drain means "finish the current item", and a
retry is part of finishing it. Between items is where drain lands.

Every writer replaces the file whole, so a reader never finds it half written. A file that cannot be read (damaged
by hand) is no signal, never an exception; while a pause stands, it keeps the pause and the console names it.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

PAUSE = "pause"
DRAIN = "drain"
STOP = "stop"
_VALID = {PAUSE, DRAIN, STOP}

CONTROL_FILE = "control.json"
# How the console line a run writes when it starts holding at a pause ends; the page reads it to say "paused"
HELD_LINE_END = "- waiting for `unpause` or `stop`"
_POLL_S = 2.0
# The seconds this process has waited out a pause, so a step timed across one counts only its work (DEFECTS 334: a fix
# call paused for 54 minutes was logged at 58:16, "one frame takes 1165 s")
_paused_s = 0.0

__all__ = ["PAUSE", "DRAIN", "STOP", "HELD_LINE_END", "is_run_holding", "read_signal", "read_paused_seconds", "request", "clear",
           "wait_out_pause_and_read_signal"]


def _build_signal_path(run_dir: Path) -> Path:
    return run_dir / CONTROL_FILE


def read_paused_seconds() -> float:
    """The seconds this process has spent waiting out pauses so far."""

    return _paused_s


def _read_signal_or_fault(run_dir: Path) -> tuple[str | None, str]:
    """The signal the file asks for, and why the file could not be read ("" when it could, or is not there)."""

    path = _build_signal_path(run_dir)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, ""                  # no file, or removed by a clear: no signal
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        return None, f"{path} cannot be read ({error}); it holds {text[:80]!r}"
    if not isinstance(data, dict):
        return None, f"{path} cannot be read (it holds no object); it holds {text[:80]!r}"
    signal = data.get("signal")

    return (signal if signal in _VALID else None), ""


def read_signal(run_dir: Path) -> str | None:
    """The signal the run's control file asks for; none when there is no file or it cannot be read."""

    signal, _ = _read_signal_or_fault(run_dir)

    return signal


def is_run_holding(run_dir: Path,
                   log_path: Path | None) -> bool:
    """Whether the run is holding at its pause now: a pause is asked, and the last line of its console says it holds
    (a run sending a model call when the pause came holds only once that call ends)."""

    if read_signal(run_dir) != PAUSE or log_path is None or not log_path.is_file():
        return False
    with log_path.open("rb") as log:
        log.seek(max(0, log_path.stat().st_size - 2000))
        lines = [line for line in log.read().decode("utf-8", "replace").splitlines() if line.strip()]

    return bool(lines) and lines[-1].endswith(HELD_LINE_END)


def request(run_dir: Path,
            signal: str,
            by: str = "cli") -> None:
    if signal not in _VALID:
        raise ValueError(f"{signal!r} is not one of {sorted(_VALID)}")
    path = _build_signal_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Replaced whole: a reader polling the file never finds it empty, which would lift a pause
    written = path.with_name(f"{path.name}.writing")
    written.write_text(json.dumps({
        "signal": signal,
        "requestedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "requestedBy": by,
    }, indent=2), encoding="utf-8")
    os.replace(written, path)


def clear(run_dir: Path) -> None:
    _build_signal_path(run_dir).unlink(missing_ok=True)


def wait_out_pause_and_read_signal(run_dir: Path,
                                   logger: logging.Logger | None = None) -> str | None:
    """Block while paused; return the signal that needs acting on."""

    # Returns `STOP` or `DRAIN` for the caller to act on, and `None` when there is nothing pending. A
    # `PAUSE` is consumed here by waiting it out, so a caller never has to handle it.

    signal = read_signal(run_dir)
    if signal != PAUSE:
        return signal

    if logger is not None:
        logger.info(f"  paused {HELD_LINE_END}")
    global _paused_s
    paused_at = time.monotonic()
    named_fault = ""
    while True:
        time.sleep(_POLL_S)
        signal, fault = _read_signal_or_fault(run_dir)
        # A file damaged while paused lifts nothing: the pause stands until the file reads again or is removed
        if fault:
            if logger is not None and fault != named_fault:
                logger.warning(f"  {fault}; the run stays paused")
            named_fault = fault
            continue
        if signal == PAUSE:
            continue
        _paused_s += time.monotonic() - paused_at
        if logger is not None:
            logger.info(f"  resumed ({signal or 'pause cleared'})")

        return signal
