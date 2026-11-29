"""Every file the repository ships is a real file: a symbolic link does not unpack on Windows."""

from __future__ import annotations

from pathlib import Path

from support import harness

def _find_repository_root() -> Path:
    """The folder that holds the Containerfile, the repository's root."""

    folder = Path(__file__).resolve().parent
    while not (folder / "Containerfile").is_file():
        folder = folder.parent

    return folder


REPO_ROOT = _find_repository_root()

# folders and files the repository ignores (.gitignore): this machine's own, never shipped
_IGNORED_TOP_LEVEL = {"inbox", "output", "ui", "models", "knowledge", "temp", "internal", "tasks", "AGENTS.md",
                      "CLAUDE.md", "HANDOFF.md", "message-to-others-agent.md", "message-watchers.txt"}
_IGNORED_ANYWHERE = {"node_modules", "__pycache__", ".cache", ".playwright-mcp", ".git", "real_media", "dist",
                     "test-results", "playwright-report", "e2e-real"}


def _is_ignored(path: Path) -> bool:
    relative = path.relative_to(REPO_ROOT)
    if relative.parts[0] in _IGNORED_TOP_LEVEL or relative.parts[0].startswith(".claude"):
        return True
    return any(part in _IGNORED_ANYWHERE or part.startswith(".venv") for part in relative.parts)


def list_shipped_links() -> list[str]:
    """The repository's shipped paths that are symbolic links, relative to its root."""

    links = []
    for path in sorted(REPO_ROOT.rglob("*")):
        if path.is_symlink() and not _is_ignored(path):
            links.append(path.relative_to(REPO_ROOT).as_posix())
    return links


def test_the_repository_unpacks_on_windows_with_no_link_in_it_defect():
    # Defect: GitHub's archive of main stopped unpacking on Windows at the frame classifier's face model, a link to
    # ../../weights/, so a new user's setup broke at its first step. Fix: the face model is a real file there.
    links = list_shipped_links()
    harness.check("no shipped file is a symbolic link", links == [], f"links: {links}")
