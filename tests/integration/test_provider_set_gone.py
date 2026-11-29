"""A run made on a provider set the settings no longer hold (made data: settings files on disk with the sets "gpu-box"
and "Office", a run folder keeping "Laptop", an invented recording): before the fix the real run command refused the resume
by the set's name before any phase; now it goes on with the default set and keeps the folder's file as it was."""

from __future__ import annotations

import argparse
import json
import logging
import tempfile
from pathlib import Path

from support import harness

import config
from cli import run_command
from models import output_contract
from services import model_capability_service
from services import transcription_service

_SETTINGS = {"hosts": {"lmstudio": {"url": "http://localhost:1234/v1"}},
             "providerSets": {"gpu-box": {"hosts": {"lmstudio": {"url": "http://gpu-box.example:8090/v1"}}},
                              "Office": {"hosts": {"lmstudio": {"url": "http://office.example:8080/v1"}}}}}


def test_a_resume_of_a_run_made_on_a_removed_machine_is_not_refused_for_its_set():
    root = Path(tempfile.mkdtemp())
    settings_folder = root / "settings"
    settings_folder.mkdir()
    (settings_folder / "playbook.default.json").write_text(json.dumps(_SETTINGS), encoding="utf-8")
    video = root / "inbox" / "Gateway-weekly.mp4"
    video.parent.mkdir()
    video.write_bytes(b"<an invented recording>")
    run_folder = root / "output" / "Gateway-weekly"
    run_folder.mkdir(parents=True)
    kept_file = run_folder / output_contract.RETIRED_RUN_WORKER_SET_FILE
    kept_file.write_text('{"name": "Laptop"}', encoding="utf-8")
    logger = logging.getLogger("provider-set-gone")
    errors: list[str] = []
    logger.error = lambda message, *args: errors.append(str(message) % args if args else str(message))
    args = argparse.Namespace(target_file=video, output_root=run_folder, only_phase=None, from_phase=None, to_phase=None,
                              worker_indexes=[], is_resuming=True, is_dry_run=True, is_forced=True, is_queued=False,
                              profile_name="", tags=[], ingesting_profile="", is_run_as_audio=False, phase_models=[],
                              workflow="", speed_preset="", speed_settings=[], provider_set="", logger=logger)
    previous = (config.DEFAULT_CONFIG_FILE, config.LOCAL_CONFIG_FILE, config.PLAYBOOK_ROOT, config.PROFILE_NAME,
                config.PROVIDER_SET_NAME, config.settings)
    config.DEFAULT_CONFIG_FILE = settings_folder / "playbook.default.json"
    config.LOCAL_CONFIG_FILE = settings_folder / "playbook.local.json"
    config.PLAYBOOK_ROOT, config.PROFILE_NAME = settings_folder, ""
    config.PROVIDER_SET_NAME = config.DEFAULT_PROVIDER_SET_NAME
    saved = (transcription_service.describe_available_engine, model_capability_service.check_phase_capabilities)
    transcription_service.describe_available_engine = lambda settings: "audio: test engine"
    model_capability_service.check_phase_capabilities = lambda: []
    try:
        try:
            run_command.cmd_run(args)
        except Exception as error:  # a dry run of an invented recording may stop later; only the set refusal matters
            errors.append(str(error))
        name_in_force = config.PROVIDER_SET_NAME
    finally:
        (transcription_service.describe_available_engine, model_capability_service.check_phase_capabilities) = saved
        (config.DEFAULT_CONFIG_FILE, config.LOCAL_CONFIG_FILE, config.PLAYBOOK_ROOT, config.PROFILE_NAME,
         config.PROVIDER_SET_NAME, config.settings) = previous
    harness.check("no refusal names the gone set", not any("'Laptop'" in error for error in errors), str(errors))
    harness.check("the run is on the default set", name_in_force == config.DEFAULT_PROVIDER_SET_NAME, name_in_force)
    harness.check("the folder's record is left as it was", json.loads(kept_file.read_text(encoding="utf-8")) == {"name": "Laptop"},
                  kept_file.read_text(encoding="utf-8"))
