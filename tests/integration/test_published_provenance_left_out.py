"""A made run's phase 4 store with one frame left out by the real `leave_out` tool, then the real publishing step:
the published folder's `provenance.json` names the frame and its reason (DEFECTS 764). Made data: the case file's
rendered order-form recording and its invented document."""

import json
import tempfile
from pathlib import Path

from support import harness

from cases import test_illustration_actions as action_cases
from models import output_contract
from services import document_file_service
from services import illustration_action_service
from services import publication_service


def test_a_frame_left_out_in_phase_4_is_named_in_the_published_provenance_defect():
    # The defect: `provenance.json` read "leftOut": [] for every run, whatever the chapters left out. The fix: the
    # publishing step carries the frames left out, and their reasons, into it.
    paths, video = action_cases._build_run(Path(tempfile.mkdtemp()))
    store = action_cases._build_store()
    context = action_cases._build_context(paths, video)
    illustration_action_service.run_action(context, store, "look", {"frame": "frame-000"})
    illustration_action_service.run_action(context, store, "leave_out",
                                           {"frame": "frame-000", "reason": "Jonas reads every field of the form aloud"})
    document_file_service.write_image_store(paths, store)
    result = publication_service.publish_document(action_cases._load_run_context(paths))
    provenance = json.loads((result.document.parent / output_contract.DOCUMENT_PROVENANCE_FILE).read_text(encoding="utf-8"))
    harness.check("the provenance names the left-out frame with its reason",
                  [(row.get("frame"), row.get("reason")) for row in provenance.get("leftOut") or []]
                  == [("frame-000", "Jonas reads every field of the form aloud")], str(provenance.get("leftOut")))
