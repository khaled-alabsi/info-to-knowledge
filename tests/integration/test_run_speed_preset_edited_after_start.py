"""A run started as Fast read "Speed: Custom" on its page once the Fast preset sent more frames per call: its folder
kept Fast's values of then and no list of changes by hand, and the page took every stored value as a change. Made
data: an invented run folder holding such a record, read back through the real server route the page reads."""

import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from support import harness

import config
from models import output_contract
from services import job_queue_service
from services import run_status_service
from services import web_api_service


def _make_run_started_as_old_fast() -> Path:
    root = Path(tempfile.mkdtemp())
    run = root / "output" / "Gateway-weekly"
    run.mkdir(parents=True)
    (run / output_contract.LOOP_ITEMS_FILE).write_text(json.dumps({"schemaVersion": 1, "items": []}), encoding="utf-8")
    old_fast = {**config.settings.speed_presets["fast"], "framesProcessing.framesPerCall": 3}
    (run / output_contract.RUN_SPEED_FILE).write_text(
        json.dumps({"preset": "fast", "values": old_fast, "name": "fast"}), encoding="utf-8")

    return root


def test_a_run_started_as_fast_before_fast_changed_reads_fast_on_its_page_defect():
    # Before: the page read the run's stored Fast values as changes by hand and named the speed Custom. Now: the run's
    # speed comes with no change by hand, so the page names it Fast.
    root = _make_run_started_as_old_fast()
    saved = (dict(run_status_service.RUN_ROOTS), job_queue_service.QUEUE_DIR)
    run_status_service.RUN_ROOTS.clear()
    run_status_service.RUN_ROOTS.update({"output": root / "output"})
    job_queue_service.QUEUE_DIR = root / "ui"
    try:
        answer = TestClient(web_api_service.build_app()).get("/api/runs/output/Gateway-weekly")
    finally:
        run_status_service.RUN_ROOTS.clear()
        run_status_service.RUN_ROOTS.update(saved[0])
        job_queue_service.QUEUE_DIR = saved[1]
    speed = (answer.json().get("run") or answer.json()).get("speed") or {}
    harness.check("the page gets the run's speed as Fast with no change by hand",
                  answer.status_code == 200 and speed.get("preset") == "fast" and speed.get("changes") == {},
                  answer.text[:400])
