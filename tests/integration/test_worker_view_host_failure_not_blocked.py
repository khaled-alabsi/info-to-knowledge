"""A chapter's card in "What the worker saw" said "blocked" while a retried run was writing it again, and each call the
model host failed was titled "blocked" as if the worker had stopped. Made data: an invented run folder whose writing
conversation holds two host failures and the worker answering after them, read back through the real server routes
the page reads."""

import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from support import harness

from services import run_status_service
from services import web_api_service


def _make_run() -> Path:
    root = Path(tempfile.mkdtemp())
    log = root / "output" / "Lakeside-handover" / "04_writing" / "logs" / "conversation.jsonl"
    log.parent.mkdir(parents=True)
    rows = [{"followUp": "chapter-06-text", "blocked": "the host failed: APIConnectionError: Connection error."},
            {"followUp": "chapter-06-text", "blocked": "the host failed: APIConnectionError: Connection error."},
            {"followUp": "chapter-06-text", "thinking": "", "said": "", "calls": [{"name": "look", "args": {"frame": "frame-056"}}],
             "promptTokens": 29626},
            {"followUp": "chapter-06-text", "tool": "look", "result": "frame-056: 723 x 631 pixels"}]
    log.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")

    return root


def test_a_chapter_written_again_after_the_host_failed_is_not_shown_blocked_defect():
    # Before: the chapter's card read "blocked" and both failed calls were titled "blocked". Now: the card reads
    # "asked", since the worker answers again, and each failed call is its own kind of turn.
    root = _make_run()
    saved = dict(run_status_service.RUN_ROOTS)
    run_status_service.RUN_ROOTS.clear()
    run_status_service.RUN_ROOTS.update({"output": root / "output"})
    try:
        client = TestClient(web_api_service.build_app())
        steps = client.get("/api/runs/output/Lakeside-handover/worker", params={"phase": 4}).json()["steps"]
        turns = client.get("/api/runs/output/Lakeside-handover/worker/attempt",
                           params={"ref": steps[0]["attempts"][0]["ref"]}).json()["turns"]
    finally:
        run_status_service.RUN_ROOTS.clear()
        run_status_service.RUN_ROOTS.update(saved)

    harness.check("the chapter's card reads asked, not blocked", steps[0]["attempts"][0]["status"] == "asked", str(steps))
    harness.check("each failed call is a host failure, never blocked",
                  [turn["kind"] for turn in turns] == ["host_failed", "host_failed", "turn", "result"], str(turns))
