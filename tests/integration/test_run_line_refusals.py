"""The run line as typed, parsed by the real command-line parser and run by the real run command: a Word file asked
for as pages and a slide deck asked for as text are refused before their run record is written, an unknown speed
preset is refused with exit 2, and `--queue` sends the job its speed (DEFECTS 756, 757, 758). Made data: invented
input files in a made inbox, the transcription engine and the server answered by stand-ins."""

import logging
import tempfile
from pathlib import Path

from support import harness

import config
from cli import build_parser
from cli import run_command
from services import model_capability_service
from services import server_client_service
from services import transcription_service


def _make_input(name: str) -> tuple[Path, Path]:
    root = Path(tempfile.mkdtemp())
    inbox = root / "inbox"
    inbox.mkdir()
    source = inbox / name
    source.write_bytes(b"<an invented input>")

    return source, root / "output" / source.stem


def _run_line(words: list[str]) -> tuple[int | str, list[dict]]:
    """The run line `words` parsed and run, the transcription engine, the model check and the server answered by
    stand-ins; its exit code (or the error it raised) and each body sent to the server."""

    args = build_parser().parse_args(words)
    args.logger = logging.getLogger("run-line")
    sent: list[dict] = []
    saved = (transcription_service.describe_available_engine, model_capability_service.check_phase_capabilities,
             server_client_service.call_server, config.settings)
    transcription_service.describe_available_engine = lambda settings: "audio: test engine"
    model_capability_service.check_phase_capabilities = lambda: []
    server_client_service.call_server = lambda method, path, **kwargs: (sent.append(kwargs.get("json") or {})
                                                                        or [{"job_id": "job-1", "command": []}])
    try:
        return run_command.cmd_run(args), sent
    except ValueError as error:
        return f"raised {error}", sent
    finally:
        (transcription_service.describe_available_engine, model_capability_service.check_phase_capabilities,
         server_client_service.call_server, config.settings) = saved


def _list_run_records(run_folder: Path) -> list[str]:
    return sorted(str(path.relative_to(run_folder)) for path in run_folder.rglob("run.json"))


def test_a_document_run_whose_mode_its_kind_cannot_take_leaves_no_run_record_defect():
    # The defect: a Word file run as pages, or a deck run as text, was refused after run.json was written, so a later
    # --resume took it for a started run (DEFECTS 756). The fix: both are refused before the record.
    for name, mode in (("Gateway-notes.docx", "pages-as-images"), ("AcmeSync-roadmap.pptx", "text-only")):
        source, run_folder = _make_input(name)
        code, _ = _run_line(["run", "--video", str(source), "--output", str(run_folder), "--pdf-mode", mode])
        harness.check(f"{name} as {mode} is refused", code == 2, str(code))
        harness.check(f"and leaves no run record", _list_run_records(run_folder) == [], str(_list_run_records(run_folder)))


def test_an_unknown_speed_preset_on_the_run_line_is_refused_with_exit_2_defect():
    # The defect: an unknown --speed-preset ended in a Python traceback (DEFECTS 757). The fix: exit 2 and its reason.
    source, run_folder = _make_input("Gateway-weekly.mp4")
    code, _ = _run_line(["run", "--video", str(source), "--output", str(run_folder), "--speed-preset", "nonsense"])
    harness.check("the run is refused with exit 2", code == 2, str(code))


def test_a_queued_run_line_sends_the_job_its_speed_defect():
    # The defect: `run --queue` dropped --speed-preset and --speed-setting, and the job ran at another speed (DEFECTS
    # 758). The fix: the job is sent both, and a wrong setting is refused before anything is queued.
    source, run_folder = _make_input("Gateway-weekly.mp4")
    code, sent = _run_line(["run", "--video", str(source), "--output", str(run_folder), "--queue", "--speed-preset",
                            "fast", "--speed-setting", "framesProcessing.isCritiqueOn=false"])
    harness.check("the job is queued", code == 0, str(code))
    harness.check("with its speed", [(body.get("speed_preset"), body.get("speed_settings")) for body in sent]
                  == [("fast", {"framesProcessing.isCritiqueOn": False})], str(sent))
    code, sent = _run_line(["run", "--video", str(source), "--output", str(run_folder), "--queue", "--speed-setting",
                            "framesProcessing.isCritiqueOn=maybe"])
    harness.check("a wrong setting is refused before it is queued", (code, sent) == (2, []), str((code, sent)))
