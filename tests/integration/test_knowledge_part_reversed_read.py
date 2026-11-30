"""A knowledge part run whole through `document_knowledge_service.run_batch` on a made document (every word invented),
its stand-in model asking to read the document's blocks from the last to the first (DEFECTS 781)."""

import logging
import re
import tempfile
from pathlib import Path

from langchain_core.messages import ToolMessage

from support import fakes, harness

from models.batch_run_request import BatchRunRequest
from models.run_paths import RunPaths
from services import document_folder_service
from services import document_knowledge_service

DOCUMENT = "# Gateway guide\n\nThe router picks the ledger shard from the tenant id.\n\nJonas owns AcmeSync.\n"


def test_a_read_named_last_to_first_is_refused_and_the_part_goes_on_defect():
    # The defect: a read from B3 back to B1 returned an empty reply, the console line took its first line and the pass
    # crashed before the turn was saved. The fix: such a read is refused with its reason, and the part goes on.
    folder = Path(tempfile.mkdtemp())
    paths = RunPaths(repository=folder, module=folder.name, output_root_override=folder)
    paths.summary.parent.mkdir(parents=True, exist_ok=True)
    paths.summary.write_text(DOCUMENT, encoding="utf-8")
    document = document_folder_service.build_document_path(paths)
    document.parent.mkdir(parents=True)
    document.write_text(DOCUMENT, encoding="utf-8")
    state = document_knowledge_service.start_knowledge(paths=paths, asked={"pass": "knowledge", "wishes": ""})
    model = fakes.scripted(fakes.tool_call("read_blocks", first="B3", last="B1"),
                           fakes.tool_call("finish_batch", summary="nothing to add"))
    request = BatchRunRequest(paths=paths, state=state, number=1, model=model, log=logging.getLogger("test"))
    is_closed, calls, reason = document_knowledge_service.run_batch(request=request)
    answers = [re.sub(r"^\[M\d+\] ", "", str(message.content)) for message in model.calls[-1]
               if isinstance(message, ToolMessage)]
    harness.check("the part closes", is_closed, f"{calls} {reason}")
    harness.check("the read is refused with its reason", answers and answers[0].startswith("Refused:"), str(answers))
