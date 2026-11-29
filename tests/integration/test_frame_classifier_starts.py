"""Phase 2 starts the frame knowledge classifier through the command its settings name, on a rendered test scene:
on a machine with the program's `.venv`, and in the container image, whose Python has the packages installed
system-wide and no `.venv`."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from support import harness

import config
from services import knowledge_filter_service

SCENE = Path(__file__).resolve().parents[1] / "resources" / "scenes" / "board-ticket-a.png"


def test_the_frame_classifier_runs_in_the_container_image_defect():
    # Defect: in the container phase 2 failed with "the program's environment is missing: build .../.venv": the
    # classifier's start script ran only from a .venv, and the image has none. Fix: with I2K_CONTAINER=1 it runs the
    # image's own python3.
    frames_dir = Path(tempfile.mkdtemp()) / "frames"
    frames_dir.mkdir()
    shutil.copy(SCENE, frames_dir / "frame-001.png")
    command = knowledge_filter_service.resolve_playbook_path(config.settings.frames.knowledge_classifier_command)
    decisions = knowledge_filter_service.read_decisions(frames_dir, command, knowledge_filter_service.TAGS_TASK)
    harness.check("the classifier tags the one frame", [row["frame"] for row in decisions["frames"]],
                  ["frame-001.png"])
