"""A document's flowchart reached the reader as Mermaid's "Expecting ... got 'PIPE'" error: an arrow's label bar was
written once more after the box the arrow points at (`A -->|"route"|n1["..."]| B`), and the program's check did not
name it. Made data: an invented document holding such a diagram, mended the way every document's diagrams are."""

from support import harness

from utils import mermaid_text_utils

DOCUMENT = """# AcmeSync routing

Requests from the Gateway take one of two routes. [F07, S0012]

```mermaid
flowchart LR
  Local["Local Hub"] -->|"request"| Gate["Gateway"]
  subgraph G_cloud["Cloud"]
    direction TB
    Dev["dev box"] --> Db["Jonas's database"]
    Dev -->|"override route"|n1["..."]| Local
  end
```

The override route skips the Gateway. [S0013]
"""


def test_a_label_bar_written_again_after_its_box_is_mended_to_draw_defect():
    # The second bar after `n1["..."]` broke the whole diagram; now it is the arrow on to the next box
    block = DOCUMENT.split("```mermaid\n", 1)[1].split("```", 1)[0]
    harness.check("the check names the stray bar", any("`|` after a box" in problem
                  for problem in mermaid_text_utils.find_syntax_problems(block)),
                  str(mermaid_text_utils.find_syntax_problems(block)))
    mended = mermaid_text_utils.repair_fenced_blocks(DOCUMENT)
    harness.check("the bar becomes an arrow to the next box", 'n1["..."] --> Local' in mended, mended)
    harness.check("the other arrows keep their labels", '-->|"request"| Gate' in mended, mended)
    harness.check("the text outside the diagram stays", "skips the Gateway" in mended, mended)
    mended_block = mended.split("```mermaid\n", 1)[1].split("```", 1)[0]
    harness.check("the mended diagram passes the check", not mermaid_text_utils.find_syntax_problems(mended_block),
                  mended_block)
