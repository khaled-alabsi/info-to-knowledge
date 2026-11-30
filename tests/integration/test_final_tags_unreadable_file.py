"""A final answer's tags written onto a run whose `run-tags.json` does not read, through the real tag inventory over made
run folders and the real tag write (DEFECTS 768). Made data: invented run folders and tags."""

import logging
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from support import harness

import config
from models import output_contract
from services import run_tags_service
from services import write_conversation_service


class _Lines(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


def test_a_final_answer_s_tags_on_a_run_with_an_unreadable_tags_file_end_nothing_defect():
    # The defect: the write raised `UnreadableRunTagsError` out of phase 4 after the final answer was accepted. The fix:
    # the tags are not kept, the console names the file, and the file stays for the owner to repair.
    workspace = Path(tempfile.mkdtemp())
    output, knowledge = workspace / "output", workspace / "knowledge"
    for folder, tags in ((output / "acmesync-gateway-review", ["gateway"]), (knowledge / "refund-talk", ["gateway", "refunds"])):
        folder.mkdir(parents=True)
        run_tags_service.write_tags(folder, tags)
    run_folder = output / "jonas-sprint-planning"
    run_folder.mkdir()
    tags_file = run_folder / output_contract.RUN_TAGS_FILE
    tags_file.write_text('{"tags": "gateway"}', encoding="utf-8")
    log = logging.getLogger("test-final-tags")
    lines = _Lines()
    log.addHandler(lines)
    ctx = SimpleNamespace(paths=SimpleNamespace(output_root=run_folder), log=log)
    with mock.patch.object(config, "DOCUMENT_ROOT", output), mock.patch.object(config, "WORKSPACE_ROOT", workspace):
        try:
            write_conversation_service._add_worker_tags(ctx, ["Gateway", "Refunds"])
            raised = ""
        except Exception as error:  # noqa: BLE001 (the defect is that it raises)
            raised = repr(error)
    harness.check("the tags step ends without an error", not raised, raised)
    harness.check("the console names the tags file", any(str(tags_file) in line for line in lines.lines), str(lines.lines))
    harness.check("the file is left as it was", tags_file.read_text(encoding="utf-8") == '{"tags": "gateway"}')
