"""The settings the container's page reads, through the real loader and this repository's own container profile
(`playbook.container.json`), as a new user on Windows sets it up from `docs/container.md`: a settings file written by
Windows PowerShell, and the Settings page's check of which model servers answer."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from support import harness

import config
from services import host_model_service
from services import setup_check_service


def test_a_settings_file_powershell_wrote_is_read_defect():
    # Defect: PowerShell's Set-Content wrote playbook.local.json with a byte-order mark, and the program ignored the
    # whole file. Fix: the settings files are read as utf-8-sig.
    path = Path(tempfile.mkdtemp()) / "playbook.local.json"
    settings_text = json.dumps({"hosts": {"lmstudio": {"url": "http://192.168.127.254:1234/v1"}}})
    path.write_text(settings_text, encoding="utf-8-sig")
    harness.check("the host address in the file is read",
                  config.read_settings_file(path).get("hosts", {}).get("lmstudio", {}).get("url")
                  == "http://192.168.127.254:1234/v1", path.read_bytes()[:40].hex())


def test_the_container_page_checks_the_servers_on_the_users_machine_defect():
    # Defect: on a Windows test machine the container's Settings page said every model's server "at
    # http://localhost:1234/v1 does not answer" while the host's server answered: the check read no profile. Fix: it
    # reads the process's profile.
    answering = "http://host.containers.internal:1234/v1"
    profile_before = config.PROFILE_NAME
    config.PROFILE_NAME = "container"
    setup_check_service.set_host_lister(lambda provider, base_url: ["qwen3.6-35b-a3b-mtp", "lfm2.5-vl-3b"]
                                        if base_url == answering else None)
    try:
        missing = setup_check_service.list_missing_providers()
    finally:
        config.PROFILE_NAME = profile_before
        setup_check_service.set_host_lister(host_model_service.list_host_models)
    reasons = [entry["reason"] for entry in missing]
    harness.check("no model's server is named as not answering", not any("does not answer" in reason for reason in reasons),
                  str(reasons))
