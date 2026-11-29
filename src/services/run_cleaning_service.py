"""Delete what a done run no longer needs, for the Manager tab's Clean (the owner: "when I do run I only need the
output, anything else I might want to delete").

Two parts can be deleted, each on its own: the run's recording (kept in its run folder, or its video still in the
inbox) and its run files (frames, notes, logs, call records, phase working files). What is never deleted is the
output: the published document folder, the document versions the Open document menu lists, and the few small records
the page needs to show the run as done with its document (its run record, its name, tags and choices). A recording
deleted leaves its fingerprint in `.cleaned.json`, so the same recording is still found as processed once.

Only a done run with no process writing it and no queued job naming it is cleaned: deleting under a running run would
pull its files from under it.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import config
from models import output_contract
from models.run_paths import RunPaths
from services import document_folder_service
from services import document_pass_service
from services import job_queue_service
from services import profile_version_service
from services import recording_compression_service
from services import recording_hash_service
from services import run_recording_service
from services import run_reset_service
from services import run_status_service
from utils import json_store_utils

__all__ = ["RECORDING_PART", "RUN_FILES_PART", "CLEAN_PARTS", "CLEANED_FILE", "read_cleaned_hash", "list_runs",
           "clean_runs"]

RECORDING_PART = "recording"
RUN_FILES_PART = "run-files"
CLEAN_PARTS = (RECORDING_PART, RUN_FILES_PART)
# Written in the run folder when its recording is deleted: the recording's SHA-256, for the processed-once check
CLEANED_FILE = ".cleaned.json"
_RECORDING_DIR = "recording"
_OPEN_JOB_STATES = ("queued", "running", "retrying", "blocked")
# The run folder's small records the page reads to show the run, its name and its choices, at its top level
_KEPT_RECORD_NAMES = ("run-name.json", "run-tags.json", "branch.json", "ingesting-profile.json", CLEANED_FILE)
# Phase 4's records the run list reads its topic and agenda from
_KEPT_WRITING_NAMES = ("parts.json", "summary.json")


def _is_kept_record(path: Path) -> bool:
    """Whether a file at the run folder's top level is one of the records the page needs: a run choice
    (`run-*.json`), a name, tags, a branch or profile record, or the cleaning record."""

    return path.is_file() and (path.name in _KEPT_RECORD_NAMES or (path.name.startswith("run-") and path.suffix == ".json"))


def _list_kept_paths(folder: Path) -> set[Path]:
    """Every file and folder of the run folder that holds its output or a record the page needs, resolved: the
    published document folder, `04_document.md`, the topic and agenda records, the document versions (phase 4's set
    aside, phase 7's before and after each pass), each run record and the top-level records."""

    kept = {folder / output_contract.SUMMARY_FILE, folder / profile_version_service.VERSIONS_DIR,
            folder / ".edits"}
    paths = RunPaths(repository=folder, module=folder.name, output_root_override=folder)
    if paths.summary.is_file():
        kept.add(document_folder_service.build_document_dir(paths))
    writing = folder / output_contract.WRITING_DIR_NAME
    kept |= {writing / name for name in _KEPT_WRITING_NAMES}
    reshaping = document_pass_service.build_reshaping_dir(folder)
    kept |= set(reshaping.glob(f"{document_pass_service.BEFORE_FILE}"))
    kept |= set(reshaping.glob(f"{document_pass_service.EARLIER_DIR}/*/{document_pass_service.BEFORE_FILE}"))
    kept |= set(reshaping.glob(f"{document_pass_service.EARLIER_DIR}/*/{document_pass_service.AFTER_FILE}"))
    kept |= set((folder / "logs").glob("*/run.json"))
    kept |= {path for path in folder.iterdir() if _is_kept_record(path)}

    return {path.resolve() for path in kept if path.exists()}


def _list_run_files(folder: Path,
                    kept: set[Path]) -> list[Path]:
    """The files of the run folder that are neither its output nor a kept record nor its recording: what deleting the
    run files removes. A folder holding something kept is walked into; any other folder is listed as one file."""

    found: list[Path] = []
    pending = [folder]
    while pending:
        current = pending.pop()
        for path in current.iterdir():
            resolved = path.resolve()
            if resolved in kept or (current == folder and path.name == _RECORDING_DIR):
                continue
            if path.is_dir() and not path.is_symlink() and any(item == resolved or resolved in item.parents for item in kept):
                pending.append(path)
                continue
            found.append(path)

    return found


def _count_bytes(path: Path) -> int:
    """The bytes a file or a folder holds on disk; a hard link is counted as a file of its own."""

    if path.is_symlink() or path.is_file():
        return path.lstat().st_size
    if not path.is_dir():
        return 0

    return sum(item.lstat().st_size for item in path.rglob("*") if item.is_file() and not item.is_symlink())


def _find_recording(folder: Path) -> tuple[Path | None, bool]:
    """The run's recording that deleting the recording removes, and whether it sits in the inbox: the one kept in its
    run folder, else the video its record names while that is in the inbox; (None, False) when neither is there."""

    kept = run_recording_service.find_stored_recording(folder)
    if kept is not None:
        return kept, False
    named = run_status_service.describe_run_video(folder)
    if named and Path(named).exists() and config.INBOX_DIR.resolve() in Path(named).resolve().parents:
        return Path(named), True

    return None, False


def _list_open_job_folders() -> set[Path]:
    """The run folders a waiting, running, retrying or blocked job of the queue names."""

    jobs = job_queue_service.list_jobs(config.UI_DIR)

    return {Path(job.request.output_root).resolve() for job in jobs if job.status in _OPEN_JOB_STATES}


def _is_cleanable(folder: Path,
                  open_folders: set[Path],
                  processes: list[str]) -> bool:
    """Whether the run is done, with no process writing it and no queued job naming it."""

    return (run_recording_service.is_run_done(run_status_service.load_newest_record(folder))
            and folder.resolve() not in open_folders
            and not run_reset_service.list_live_runs(folder, processes))


def _describe_run(run: dict) -> dict:
    """One row of the list: the run, the bytes its output keeps, and the bytes each part would free."""

    folder = Path(run["folder"])
    kept = _list_kept_paths(folder)
    recording, is_in_inbox = _find_recording(folder)

    return {"root": run["root"], "name": run["name"], "display_name": run.get("display_name") or "",
            "output_bytes": sum(_count_bytes(path) for path in kept),
            "recording_bytes": _count_bytes(recording) if recording is not None else 0,
            "is_recording_in_inbox": is_in_inbox,
            "run_files_bytes": sum(_count_bytes(path) for path in _list_run_files(folder, kept))}


def read_cleaned_hash(folder: Path) -> str:
    """The SHA-256 of the recording a cleaning deleted from this run, or "" when none was deleted."""

    try:
        record = json_store_utils.read_json(folder / CLEANED_FILE)
    except (OSError, ValueError):
        return ""

    return str(record.get("recording_sha256") or "") if isinstance(record, dict) else ""


def list_runs() -> list[dict]:
    """Every done run that can be cleaned now, with what each part would free, in the run list's order."""

    open_folders = _list_open_job_folders()
    processes = run_reset_service.list_run_processes()

    return [_describe_run(run) for run in run_status_service.list_run_folders()
            if _is_cleanable(folder=Path(run["folder"]), open_folders=open_folders, processes=processes)]


def _delete_recording(folder: Path) -> int:
    """The run's recording deleted, its fingerprint kept in `.cleaned.json` first; the bytes freed."""

    recording, _ = _find_recording(folder)
    if recording is None:
        return 0
    sha256 = (recording_compression_service.read_compression(folder).get("original_sha256")
              or recording_hash_service.compute_recording_hash(recording))
    json_store_utils.write_json(folder / CLEANED_FILE, {"recording_sha256": sha256, "recording": recording.name})
    freed = _count_bytes(recording)
    # STEP 2: the recording and, when it was kept in the run folder, the folder that held it
    target = folder / _RECORDING_DIR if recording.resolve().is_relative_to((folder / _RECORDING_DIR).resolve()) else recording
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()

    return freed


def _delete_run_files(folder: Path) -> int:
    """Every run file deleted, the output and the kept records left; the bytes freed."""

    freed = 0
    for path in _list_run_files(folder, _list_kept_paths(folder)):
        freed += _count_bytes(path)
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()

    return freed


def clean_runs(folders: list[Path],
               parts: list[str]) -> dict:
    """The parts named deleted from each run folder that can be cleaned now; the bytes freed and the run folders left
    out because a run or a job holds them or they are not done."""

    open_folders = _list_open_job_folders()
    processes = run_reset_service.list_run_processes()
    freed = 0
    left_out = []
    for folder in folders:
        if not _is_cleanable(folder=folder, open_folders=open_folders, processes=processes):
            left_out.append(folder.name)
            continue
        if RECORDING_PART in parts:
            freed += _delete_recording(folder)
        if RUN_FILES_PART in parts:
            freed += _delete_run_files(folder)

    return {"freed_bytes": freed, "left_out": left_out}
