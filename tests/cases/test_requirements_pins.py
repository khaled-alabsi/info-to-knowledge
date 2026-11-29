"""`requirements.txt` pins every library a fresh install could take in a version the code cannot run with.

A machine set up long ago keeps the versions it installed then, so a library left unpinned breaks only on a new
install, such as the container image's build."""

from __future__ import annotations

import re
from pathlib import Path

from support import harness


def _find_repository_root() -> Path:
    """The folder that holds `requirements.txt` and the program's `src/`."""

    folder = Path(__file__).resolve().parent
    while not (folder / "requirements.txt").is_file():
        folder = folder.parent

    return folder


def _read_pin(package: str) -> str:
    """The version line of `package` in `requirements.txt`, "" when the file does not name it."""

    text = (_find_repository_root() / "requirements.txt").read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(package)}\s*([<>=!~].*)$", text, re.MULTILINE)

    return match.group(1).strip() if match else ""


def test_pyav_is_pinned_below_the_version_faster_whisper_cannot_open_audio_with_defect():
    # Defect: the container's first run stopped in phase 1 with "open() got an unexpected keyword argument
    # 'metadata_errors'": PyAV 19, installed fresh, dropped the argument faster-whisper 1.2.1 passes. Fix: av is pinned.
    pin = _read_pin("av")
    harness.check("requirements.txt names av", pin, "==18.1.0")
