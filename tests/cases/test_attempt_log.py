"""Attempt folders: each attempt claims its own folder, and a folder an earlier life of the run left is never written
over, so the log of what that life did survives a resume."""

from __future__ import annotations

import tempfile
from pathlib import Path

from support import harness

from services import attempt_log_service


def test_an_attempt_asked_again_takes_the_next_name_and_leaves_the_earlier_folder_as_it_was():
    run_dir = Path(tempfile.mkdtemp())
    first = attempt_log_service.claim_attempt_dir(run_dir=run_dir,
                                                  phase="frames_processing",
                                                  slug="frames-001-002",
                                                  attempt=1)
    (first.directory / "validation.json").write_text("{}", encoding="utf-8")
    second = attempt_log_service.claim_attempt_dir(run_dir=run_dir,
                                                   phase="frames_processing",
                                                   slug="frames-001-002",
                                                   attempt=1)
    third = attempt_log_service.claim_attempt_dir(run_dir=run_dir,
                                                  phase="frames_processing",
                                                  slug="frames-001-002",
                                                  attempt=1)
    name_list = [log.directory.name for log in (first, second, third)]
    harness.check("attempt 1 asked three times is attempt-1, attempt-1.1, attempt-1.2",
                  name_list == ["attempt-1", "attempt-1.1", "attempt-1.2"], str(name_list))
    harness.check("the first folder keeps what it held", (first.directory / "validation.json").read_text() == "{}")


def test_a_job_with_no_step_name_claims_its_folder_under_the_phase():
    run_dir = Path(tempfile.mkdtemp())
    log = attempt_log_service.claim_attempt_dir(run_dir=run_dir,
                                                phase="finalize",
                                                slug=None,
                                                attempt=1)
    harness.check("the folder is <run>/<phase>/attempt-1", log.directory == run_dir / "finalize" / "attempt-1",
                  str(log.directory))
    harness.check("the folder exists", log.directory.is_dir())
