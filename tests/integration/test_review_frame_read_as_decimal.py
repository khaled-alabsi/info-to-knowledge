"""A made review conversation log where the reviewer looked at frame 12 sent as 12.0, and its answer naming that read
beside another search, through the real answer writer (DEFECTS 777). Made data: an invented AcmeSync review."""

import json

from support import fixtures as fx
from support import harness

from models import output_contract
from schemas import review_actions
from services import review_file_service


def test_a_frame_looked_at_as_12_0_keeps_its_search_defect():
    # The defect: the frame tool took {"frame": 12.0} and showed frame 12, but the answer writer counted frame 12 as
    # unread and dropped the reviewer's search naming it. The fix: the read frame is read as the tool reads it.
    paths = fx.make_paths()
    log = paths.output_root / output_contract.REVIEW_CONVERSATION_LOG
    log.parent.mkdir(parents=True, exist_ok=True)
    calls = [{"name": review_actions.LOOK_AT_FRAME_TOOL, "args": {"frame": 12.0}},
             {"name": "find", "args": {"words": "Gateway limit"}}]
    log.write_text(json.dumps({"followUp": "todo-01", "calls": calls}) + "\n", encoding="utf-8")
    searches = [f"{review_actions.LOOK_AT_FRAME_TOOL} 12: the Gateway's limit form", "find Gateway limit"]
    review_file_service.write_answer(paths, "todo-01", {"status": "resolved", "searches": searches})
    kept = review_file_service.read_answer(paths, "todo-01")["searches"]
    harness.check("the search naming frame 12 is kept", kept == searches, str(kept))
