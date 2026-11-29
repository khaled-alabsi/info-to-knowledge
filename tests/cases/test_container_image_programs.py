"""The container image installs every program the code starts.

Defect: in the container the page showed "server not answering": listing the runs, the inbox and the tags started
`ps`, which the slim base image lacks, and every one of those requests answered 500. Fix: the Containerfile installs
procps and lsof, and this test names every program `src/` starts or looks up."""

from __future__ import annotations

import re
from pathlib import Path

from support import harness

def _find_repository_root() -> Path:
    """The folder that holds the Containerfile and the program's `src/`."""

    folder = Path(__file__).resolve().parent
    while not (folder / "Containerfile").is_file():
        folder = folder.parent

    return folder


ROOT = _find_repository_root()

# The system package of the image that brings each program the code starts on Linux.
PACKAGE_BY_PROGRAM = {
    "ffmpeg": "ffmpeg",
    "ffprobe": "ffmpeg",
    "lsof": "lsof",
    "pandoc": "pandoc",
    "ps": "procps",
    "rsvg-convert": "librsvg2-bin",
    "soffice": "libreoffice-impress",
    "tesseract": "tesseract-ocr",
}

# Programs the code starts only on macOS or on the host, each looked up first: the image never runs them.
HOST_ONLY_PROGRAMS = {"brew", "lms", "swiftc", "caffeinate"}

# Programs every Linux base image has.
BASE_PROGRAMS = {"sh"}

_STARTED_PROGRAM = re.compile(r'(?:subprocess\.(?:run|Popen|check_output|check_call)|create_subprocess_exec)'
                              r'\(\s*\[?\s*"([A-Za-z0-9_.-]+)"')
_LOOKED_UP_PROGRAM = re.compile(r'shutil\.which\(\s*"([A-Za-z0-9_.-]+)"\s*\)')
_APT_INSTALL = re.compile(r"apt-get install -y --no-install-recommends(.*?)(?:&&|;)", re.DOTALL)


def find_programs(source_text: str) -> set[str]:
    """The names of the programs a source text starts or looks up."""

    return set(_STARTED_PROGRAM.findall(source_text)) | set(_LOOKED_UP_PROGRAM.findall(source_text))


def find_installed_packages(containerfile_text: str) -> set[str]:
    """The system packages the Containerfile's `apt-get install` lines name."""

    package_set = set()
    for package_words in _APT_INSTALL.findall(containerfile_text):
        package_set |= {word for word in package_words.replace("\\", " ").split() if word}

    return package_set


def find_missing_programs(programs: set[str], installed_packages: set[str]) -> list[str]:
    """Each program the image cannot run, with why."""

    missing_list = []
    for program in sorted(programs - HOST_ONLY_PROGRAMS - BASE_PROGRAMS):
        package = PACKAGE_BY_PROGRAM.get(program)
        if package is None:
            missing_list.append(f"{program}: no package named for it in this test")
        elif package not in installed_packages:
            missing_list.append(f"{program}: the Containerfile does not install {package}")

    return missing_list


def test_the_container_image_installs_every_program_the_code_starts_defect():
    # Defect: the container's page showed "server not answering", since listing runs started `ps` and the image had none.
    # Fix: the Containerfile installs procps and lsof, and every program `src/` starts is checked against it.
    source_text = "\n".join(path.read_text(encoding="utf-8") for path in sorted((ROOT / "src").rglob("*.py")))
    programs = find_programs(source_text)
    installed_packages = find_installed_packages((ROOT / "Containerfile").read_text(encoding="utf-8"))
    missing_list = find_missing_programs(programs, installed_packages)
    harness.check("the code starts ps and lsof", {"ps", "lsof"} <= programs, str(sorted(programs)))
    harness.check("every program the code starts is installed in the image", missing_list == [], "; ".join(missing_list))


def test_a_program_the_image_lacks_is_named():
    source_text = 'subprocess.run(["ps", "-eo"])\nsubprocess.run(["sox", "in.wav"])\nshutil.which("brew")'
    missing_list = find_missing_programs(find_programs(source_text), {"ffmpeg"})
    harness.check("a missing package and an unknown program are both named, a host-only one is not",
                  missing_list == ["ps: the Containerfile does not install procps",
                                   "sox: no package named for it in this test"], str(missing_list))
