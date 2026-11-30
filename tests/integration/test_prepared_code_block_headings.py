"""A meeting's prepared notes file whose section quotes a README in a code block, its `## setup` and `### Usage` lines
inside the block, read back by the real prepared-file reader phase 4 uses (DEFECTS 765). Made data: an invented
sprint-planning answer, invented names."""

import tempfile
from pathlib import Path

from support import fixtures as fx
from support import harness

from services import prepared_file_service

_ANSWER = """# The items discussed

## Export to the new format
### What was said
Jonas showed the AcmeSync README the export follows [S0001-S0002]:
```markdown
## setup
### Usage
Run the AcmeSync export with the Gateway token.
```
### What was decided
The export ships on Friday [S0003].
"""


def test_a_prepared_file_quoting_markdown_in_a_code_block_reads_as_one_item_defect():
    # The defect: the reader took the code block's "## setup" for a new item and "### Usage" for its section, so the
    # decision after it landed under the wrong item. The fix: lines inside a code block are the section's text.
    paths = fx.make_paths(Path(tempfile.mkdtemp()))
    path = prepared_file_service.build_prepared_path(paths, "items", None)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_ANSWER, encoding="utf-8")
    parsed = prepared_file_service.read_prepared(paths, "items", None)
    titles = [item["title"] for item in (parsed or {}).get("items", [])]
    sections = [section["name"] for item in (parsed or {}).get("items", []) for section in item["sections"]]
    harness.check("one item with its two sections", titles == ["Export to the new format"]
                  and sections == ["What was said", "What was decided"], f"{titles} {sections}")
