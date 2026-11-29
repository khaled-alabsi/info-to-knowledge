"""A message to a running worker taken back before the worker's next call (the owner: "i want to be able to cancel
this", of a message shown "waiting for its next call"). Made data: a run folder, two messages sent through the page's
own request to phase 4's worker, the first cancelled through the page's own request, then what the worker takes before
its next call read through the program's own take."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from support import harness

from models.run_identity import RunIdentity
from models.run_paths import RunPaths
from services import run_status_service
from services import run_store_service
from services import web_api_service
from services import worker_message_service

_RUN_ID = "2026-10-01_09-00"
_NAME = "AcmeSync-weekly"
_BASE = f"/api/runs/output/{_NAME}/phases/4/worker/messages"


def _build_run(root: Path) -> Path:
    """A run folder whose phase 4 is running."""

    folder = root / _NAME
    paths = RunPaths(repository=root, module=f"{_NAME}.mp4", output_root_override=folder)
    store = run_store_service.RunStore.create(paths.run_state(_RUN_ID), RunIdentity.for_run(_RUN_ID, paths),
                                              budgets={}, models=[])
    store.set_phase("finalize", "running")
    store.save()

    return folder


def test_a_message_cancelled_from_the_page_never_reaches_the_worker_defect():
    root = Path(tempfile.mkdtemp()) / "output"
    folder = _build_run(root)
    previous_roots = dict(run_status_service.RUN_ROOTS)
    run_status_service.RUN_ROOTS.clear()
    run_status_service.RUN_ROOTS["output"] = root
    try:
        client = TestClient(web_api_service.build_app())
        for text in ("Draw the Gateway flow for Jonas.", "Keep the tables."):
            sent = client.post(_BASE, json={"text": text, "role": "user", "is_question": False})
            harness.check(f"the page sends '{text}'", sent.status_code == 200, sent.text)
        cancelled = client.post(f"{_BASE}/0/cancel")
        harness.check("the page's cancel is taken", cancelled.status_code == 200, cancelled.text)
        shown = cancelled.json()["messages"]
        harness.check("the page shows the first message cancelled and the second waiting",
                      shown[0]["is_cancelled"] and not shown[1]["is_cancelled"] and not shown[1]["is_sent"], str(shown))
        path = worker_message_service.build_phase_messages_path(folder, "finalize")
        taken = worker_message_service.take_waiting(path)
        harness.check("the worker's next call takes only the message not cancelled",
                      [message["text"] for message in taken] == ["Keep the tables."], str(taken))
        late = client.post(f"{_BASE}/1/cancel")
        harness.check("a cancel after the worker took the message is refused by name",
                      late.status_code == 409 and "already has" in late.text, late.text)
    finally:
        run_status_service.RUN_ROOTS.clear()
        run_status_service.RUN_ROOTS.update(previous_roots)
