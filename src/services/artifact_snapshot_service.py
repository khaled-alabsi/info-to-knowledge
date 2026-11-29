# <!-- sync: seed/services.artifact_snapshot_service v1 -->
"""A copy of the files an attempt may overwrite, as they were before it, kept in the attempt's log folder.

Nothing restores the copy: it is a record a person reads to see what the attempt started from.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Snapshot:
    """Where the copy of an attempt's files, as they were before it, was saved."""

    directory: Path

    @classmethod
    def take(cls,
             targets: list[Path],
             into: Path) -> "Snapshot":
        into.mkdir(parents=True, exist_ok=True)
        for path in targets:
            if path.is_file():
                shutil.copy2(path, into / path.name)

        return cls(directory=into)
