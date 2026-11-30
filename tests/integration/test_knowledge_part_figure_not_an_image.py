"""A knowledge part run whole through `document_knowledge_service.run_batch` on a made document whose one figure line
links an empty file (DEFECTS 782). Every word is invented."""

import logging
import tempfile
from pathlib import Path

from support import fakes, harness

from models.batch_run_request import BatchRunRequest
from models.run_paths import RunPaths
from services import document_folder_service
from services import document_knowledge_service

DOCUMENT = "# Gateway guide\n\nThe router picks the ledger shard.\n\n![the AcmeSync gateway](resources/figure-01.png)\n"


def test_a_part_whose_figure_file_is_no_image_still_runs_defect():
    # The defect: the part's first message was built with an empty figure file's size, which raised an error before the
    # first call, on every resume. The fix: the figure is left out of the message and named, and the part runs.
    folder = Path(tempfile.mkdtemp())
    paths = RunPaths(repository=folder, module=folder.name, output_root_override=folder)
    paths.summary.parent.mkdir(parents=True, exist_ok=True)
    paths.summary.write_text(DOCUMENT, encoding="utf-8")
    document = document_folder_service.build_document_path(paths)
    (document.parent / "resources").mkdir(parents=True)
    document.write_text(DOCUMENT, encoding="utf-8")
    (document.parent / "resources" / "figure-01.png").write_bytes(b"")
    state = document_knowledge_service.start_knowledge(paths=paths, asked={"pass": "knowledge", "wishes": ""})
    model = fakes.scripted(fakes.tool_call("finish_batch", summary="nothing to add"))
    request = BatchRunRequest(paths=paths, state=state, number=1, model=model, log=logging.getLogger("test"))
    is_closed, calls, reason = document_knowledge_service.run_batch(request=request)
    harness.check("the part runs and closes", is_closed and calls == 1, f"{calls} {reason}")
