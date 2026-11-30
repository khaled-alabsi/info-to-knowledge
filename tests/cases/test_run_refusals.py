"""What `run` refuses, it refuses with exit 2 and before the run record is written, and `run --queue` sends the job
every choice `run` takes. Made data: invented input files in a made inbox, a stand-in for the server."""

import argparse
import logging
import tempfile
from pathlib import Path

from support import harness

import config
from cli import run_command
from services import model_capability_service
from services import server_client_service
from services import transcription_service


def _build_args(video: Path,
                run_folder: Path,
                **choices) -> argparse.Namespace:
    values = {"target_file": video, "output_root": run_folder, "only_phase": None, "from_phase": None,
              "to_phase": None, "worker_indexes": [], "is_resuming": False, "is_dry_run": False, "is_forced": False,
              "is_queued": False, "profile_name": "", "tags": [], "ingesting_profile": "", "is_run_as_audio": False,
              "phase_models": [], "workflow": "", "speed_preset": "", "speed_settings": [],
              "logger": logging.getLogger("run-refusals")}

    return argparse.Namespace(**{**values, **choices})


def _run_with_stand_in_engines(args: argparse.Namespace) -> int:
    """`cmd_run` with the transcription engine and the model check answered by stand-ins, the settings given back."""

    saved = (transcription_service.describe_available_engine, model_capability_service.check_phase_capabilities,
             config.settings)
    transcription_service.describe_available_engine = lambda settings: "audio: test engine"
    model_capability_service.check_phase_capabilities = lambda: []
    try:
        return run_command.cmd_run(args)
    finally:
        (transcription_service.describe_available_engine, model_capability_service.check_phase_capabilities,
         config.settings) = saved


def _make_input(name: str) -> tuple[Path, Path]:
    root = Path(tempfile.mkdtemp())
    inbox = root / "inbox"
    inbox.mkdir()
    source = inbox / name
    source.write_bytes(b"<an invented input>")

    return source, root / "output" / source.stem


def _queue_with_stand_in_server(args: argparse.Namespace) -> tuple[int, list[dict]]:
    """`cmd_run` with `--queue`, the server answered by a stand-in that keeps each body it is sent."""

    sent: list[dict] = []
    saved = server_client_service.call_server

    def answer(method: str, path: str, **kwargs) -> list[dict]:
        sent.append(kwargs.get("json") or {})
        return [{"job_id": "job-1", "command": []}]

    server_client_service.call_server = answer
    try:
        return run_command.cmd_run(args), sent
    finally:
        server_client_service.call_server = saved


def test_a_word_file_asked_for_as_pages_is_refused_before_its_run_record_is_written_defect():
    # The defect: a Word file run with --pdf-mode pages-as-images was refused after run.json was written, so a later
    # --resume took the refused run for one that had started. The fix: the refusal comes before the record.
    source, run_folder = _make_input("Gateway-notes.docx")
    code = _run_with_stand_in_engines(_build_args(source, run_folder, pdf_mode="pages-as-images"))
    records = sorted(str(path.relative_to(run_folder)) for path in run_folder.rglob("run.json"))
    harness.check("the run is refused", code == 2, str(code))
    harness.check("and leaves no run record", records == [], str(records))


def test_a_slide_deck_asked_for_as_text_is_refused_before_its_run_record_is_written_defect():
    # The defect: a slide deck run with --pdf-mode text-only was refused after run.json was written. The fix: the
    # refusal comes before the record.
    source, run_folder = _make_input("AcmeSync-roadmap.pptx")
    code = _run_with_stand_in_engines(_build_args(source, run_folder, pdf_mode="text-only"))
    records = sorted(str(path.relative_to(run_folder)) for path in run_folder.rglob("run.json"))
    harness.check("the run is refused", code == 2, str(code))
    harness.check("and leaves no run record", records == [], str(records))


def test_an_unknown_speed_preset_is_refused_with_exit_2_defect():
    # The defect: `run --speed-preset nonsense` ended in a Python traceback. The fix: it is refused with exit 2 and
    # its reason, like every other refusal of the run line.
    source, run_folder = _make_input("Gateway-weekly.mp4")
    try:
        code = _run_with_stand_in_engines(_build_args(source, run_folder, speed_preset="nonsense"))
    except ValueError as error:
        code = f"raised {error}"
    harness.check("the run is refused with exit 2", code == 2, str(code))


def test_a_queued_run_sends_its_workflow_speed_defect():
    # The defect: `run --queue --speed-preset fast` queued a job without the speed, which then ran at the folder's or
    # the settings' speed. The fix: the job is sent the preset and each changed setting.
    source, run_folder = _make_input("Gateway-weekly.mp4")
    code, sent = _queue_with_stand_in_server(_build_args(
        source, run_folder, is_queued=True, speed_preset="fast",
        speed_settings=["framesProcessing.isCritiqueOn=false"]))
    harness.check("the job is queued", code == 0, str(code))
    harness.check("with its preset", [body.get("speed_preset") for body in sent] == ["fast"], str(sent))
    harness.check("and its changed setting",
                  [body.get("speed_settings") for body in sent] == [{"framesProcessing.isCritiqueOn": False}],
                  str(sent))


def test_a_queued_run_with_a_wrong_speed_setting_is_refused_before_it_is_queued_defect():
    # The defect: a wrong --speed-setting was dropped by --queue unseen. The fix: it is refused with exit 2, as `run`
    # refuses it, and nothing is sent to the server.
    source, run_folder = _make_input("Gateway-weekly.mp4")
    code, sent = _queue_with_stand_in_server(_build_args(source, run_folder, is_queued=True,
                                                         speed_settings=["framesProcessing.isCritiqueOn=maybe"]))
    harness.check("the queue is refused", code == 2, str(code))
    harness.check("and nothing is sent", sent == [], str(sent))
