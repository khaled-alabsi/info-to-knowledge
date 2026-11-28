"""The API's provider sets: the list, a run queued on a set, an unknown set refused with 400, a run
already held by a job on another set refused with 409, and a set given to a run that is not running."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException

from support import harness

import config
from models import run_job
from models.run_job import RunJobRequest
from models.web_api_request import StartJobsRequest, ProviderSetRequest
from services import job_queue_service, run_provider_set_service, web_api_service

_SETTINGS = {"hosts": {"lmstudio": {"url": "http://localhost:1234/v1"}},
             "providerSets": {"_note": "a note",
                            "second-host": {"hosts": {"lmstudio": {"url": "http://second-host.example:1234/v1"}}},
                            "Mac": {"hosts": {"lmstudio": {"url": "http://mac.example:1234/v1"}}}}}


def _use(folder: Path) -> tuple:
    (folder / "playbook.default.json").write_text(json.dumps(_SETTINGS), encoding="utf-8")
    previous = (config.DEFAULT_CONFIG_FILE, config.LOCAL_CONFIG_FILE, config.PLAYBOOK_ROOT, config.PROFILE_NAME,
                config.PROVIDER_SET_NAME, config.settings, job_queue_service.QUEUE_DIR)
    config.DEFAULT_CONFIG_FILE, config.LOCAL_CONFIG_FILE = folder / "playbook.default.json", folder / "playbook.local.json"
    config.PLAYBOOK_ROOT, config.PROFILE_NAME, config.PROVIDER_SET_NAME = folder, "", config.DEFAULT_PROVIDER_SET_NAME
    job_queue_service.QUEUE_DIR = folder / "queue"

    return previous


def _give_back(previous: tuple) -> None:
    (config.DEFAULT_CONFIG_FILE, config.LOCAL_CONFIG_FILE, config.PLAYBOOK_ROOT, config.PROFILE_NAME,
     config.PROVIDER_SET_NAME, config.settings, job_queue_service.QUEUE_DIR) = previous


def _refusal(call) -> tuple:
    try:
        call()
    except HTTPException as exc:
        return exc.status_code, str(exc.detail)

    return 0, ""


def _queue(body: StartJobsRequest) -> list:
    return web_api_service.queue_jobs(body, SimpleNamespace(state=SimpleNamespace()))


def test_the_list_names_default_first_then_each_set_with_what_it_changes():
    previous = _use(Path(tempfile.mkdtemp()))
    try:
        listed = web_api_service.list_provider_sets()
    finally:
        _give_back(previous)
    harness.check("default first, the note is no set, each set names the settings it changes",
                  listed == {"default_set": "default",
                             "sets": [{"name": "default", "changes": [], "machine": ""},
                                      {"name": "Mac", "changes": ["hosts"], "machine": ""},
                                      {"name": "second-host", "changes": ["hosts"], "machine": ""}]},
                  str(listed))


def test_each_set_names_the_machine_it_runs_on_defect():
    # Defect: the owner could not find the main machine among the provider sets: its set showed only as "default".
    # Fix: `machine` names the default set's machine, and a set overrides it inside itself, so a set and its machine
    # are one object (the owner: one place per value); the list carries it beside each set's name.
    folder = Path(tempfile.mkdtemp())
    previous = _use(folder)
    try:
        settings = {**_SETTINGS, "machine": "main machine",
                    "providerSets": {**_SETTINGS["providerSets"],
                                   "second-host": {**_SETTINGS["providerSets"]["second-host"], "machine": "gpu-box"}}}
        (folder / "playbook.default.json").write_text(json.dumps(settings), encoding="utf-8")
        listed = web_api_service.list_provider_sets()
    finally:
        _give_back(previous)
    machine_dict = {entry["name"]: entry["machine"] for entry in listed["sets"]}
    harness.check("default names the main machine, second-host the gpu-box, a set with no entry names none",
                  machine_dict == {"default": "main machine", "Mac": "", "second-host": "gpu-box"}, str(listed))


def test_a_run_is_queued_on_a_set_and_an_unknown_set_is_refused():
    root = Path(tempfile.mkdtemp())
    previous = _use(root)
    try:
        items = [{"video": "/in/a.mp4", "output": "/out/a"}]
        queued = _queue(StartJobsRequest(items=items, provider_set="second-host"))
        unknown = _refusal(lambda: _queue(StartJobsRequest(items=items, provider_set="spare")))
        defaults = web_api_service.read_run_defaults(provider_set="second-host")
        bad_defaults = _refusal(lambda: web_api_service.read_run_defaults(provider_set="spare"))
    finally:
        _give_back(previous)
    harness.check("the job carries the set", queued[0]["request"]["provider_set"] == "second-host", str(queued))
    harness.check("an unknown set is 400 and names the sets", unknown[0] == 400 and "second-host" in unknown[1] and "'spare'" in unknown[1],
                  str(unknown))
    harness.check("the run defaults of a set are read", "workflow" in defaults, str(defaults))
    harness.check("the run defaults of an unknown set are 400 too", bad_defaults[0] == 400, str(bad_defaults))


def test_a_run_held_by_a_job_on_another_set_is_refused_with_the_reason():
    root = Path(tempfile.mkdtemp())
    previous = _use(root)
    try:
        items = [{"video": "/in/a.mp4", "output": "/out/a"}]
        _queue(StartJobsRequest(items=items, provider_set="second-host"))
        again_other = _refusal(lambda: _queue(StartJobsRequest(items=items, provider_set="Mac")))
        again_same = _refusal(lambda: _queue(StartJobsRequest(items=items, provider_set="second-host")))
        no_choice = _refusal(lambda: _queue(StartJobsRequest(items=items)))
    finally:
        _give_back(previous)
    harness.check("another set is 409 and says which set holds it, and what to do",
                  again_other[0] == 409 and "already queued on provider set 'second-host'" in again_other[1]
                  and "cancel that job first" in again_other[1], str(again_other))
    harness.check("the same set again and no choice are not refused", (again_same[0], no_choice[0]) == (0, 0),
                  str((again_same, no_choice)))


def test_a_run_that_is_not_running_is_given_another_set_and_one_with_a_running_job_is_not():
    root = Path(tempfile.mkdtemp())
    folder = root / "run"
    folder.mkdir()
    previous = _use(root)
    saved = web_api_service._resolve_folder
    web_api_service._resolve_folder = lambda root_name, name: folder
    try:
        set_pc = web_api_service.set_run_provider_set("r", "run", ProviderSetRequest(provider_set="second-host"))
        kept = run_provider_set_service.read_chosen_provider_set(folder)
        unknown = _refusal(lambda: web_api_service.set_run_provider_set("r", "run", ProviderSetRequest(provider_set="spare")))
        job = job_queue_service.queue_jobs(job_queue_service.QUEUE_DIR, [RunJobRequest(video=Path("/in/a.mp4"), output_root=folder)])[0]
        jobs = job_queue_service._load_jobs(job_queue_service.QUEUE_DIR)
        # a running job whose process is gone is marked lost: this process stands in for its run
        jobs[0].status, jobs[0].pid = run_job.JOB_RUNNING, os.getpid()
        job_queue_service._save_jobs(job_queue_service.QUEUE_DIR, jobs)
        held = _refusal(lambda: web_api_service.set_run_provider_set("r", "run", ProviderSetRequest(provider_set="Mac")))
    finally:
        web_api_service._resolve_folder = saved
        _give_back(previous)
    harness.check("the folder keeps the set", set_pc == {"provider_set": "second-host"} and kept == "second-host", f"{set_pc} {kept}")
    harness.check("an unknown set is 400", unknown[0] == 400, str(unknown))
    harness.check("a run with a running job is 409", held[0] == 409 and "stop it" in held[1], f"{held} {job.job_id}")


def test_a_stopped_run_held_by_its_blocked_job_is_given_another_set_and_the_job_moves_with_it_defect():
    # Defect: a run stopped with its job holding the queue (failed 2 tries) could not be given another provider set: the
    # change was refused while any job held it. Fix: a waiting or blocked job moves onto the new set, request and command.
    root = Path(tempfile.mkdtemp())
    folder = root / "run"
    folder.mkdir()
    previous = _use(root)
    saved = web_api_service._resolve_folder
    web_api_service._resolve_folder = lambda root_name, name: folder
    try:
        queue = job_queue_service.QUEUE_DIR
        job_queue_service.queue_jobs(queue, [RunJobRequest(video=Path("/in/a.mp4"), output_root=folder,
                                                           provider_set="second-host", is_resuming=True)])
        jobs = job_queue_service._load_jobs(queue)
        jobs[0].status = run_job.JOB_BLOCKED
        job_queue_service._save_jobs(queue, jobs)
        answer = _refusal(lambda: web_api_service.set_run_provider_set("r", "run", ProviderSetRequest(provider_set="Mac")))
        moved = job_queue_service._load_jobs(queue)[0]
        kept = run_provider_set_service.read_chosen_provider_set(folder)
    finally:
        web_api_service._resolve_folder = saved
        _give_back(previous)
    harness.check("the change is not refused", answer == (0, ""), str(answer))
    harness.check("the folder keeps the new set", kept == "Mac", kept)
    harness.check("the blocked job is on the new set", moved.request.provider_set == "Mac"
                  and moved.command.count("--provider-set") == 1
                  and moved.command[moved.command.index("--provider-set") + 1] == "Mac", str(moved.command))
    harness.check("the job still holds the queue", moved.status == run_job.JOB_BLOCKED, moved.status)
    harness.check("its lane is the new set's", job_queue_service.read_job_provider_set(moved, "default") == "Mac",
                  job_queue_service.read_job_provider_set(moved, "default"))
