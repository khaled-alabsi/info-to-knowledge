"""A batch's answer whose frame was written again by its continuation read every later section as code: the frame's
diagram held a line starting `# `, the answer was cut there, and the frame's second half with its closing fence stayed
in the merged text. Made data: an invented two-frame answer, merged with its continuation the way the frame node
merges them, then read by the frame model's own reader."""

from support import fakes
from support import frame_batch_fixtures
from support import harness

from graph.nodes.chain_attempt_loop.nodes import invoke_chain_node
from utils import frame_markdown_utils

DIAGRAM = "```mermaid\nflowchart LR\n# install the package\n  A --> B\n```"


def test_a_redone_frame_with_a_fenced_hash_line_is_read_once_after_the_merge_defect():
    first_frame = dict(frame_batch_fixtures.RECORD, frame=1)
    second_frame = dict(frame_batch_fixtures.RECORD, frame=2, diagram=DIAGRAM)
    first_text = fakes.frame_notes(frames=[first_frame, second_frame]).content
    redone_text = fakes.frame_notes(frames=[dict(second_frame, facts=["two thirds fear their bills"])]).content
    kept = invoke_chain_node._keep_missing_documents(text=redone_text,
                                                     parsed={"frames": [first_frame, second_frame]},
                                                     redone={2})
    whole_text = f"{invoke_chain_node._drop_frame_documents(text=first_text, numbers={2}).rstrip()}\n\n{kept}"
    parsed = frame_markdown_utils.parse_answer(whole_text, is_addition=False)
    frame_list = [record.get("frame") for record in parsed["frames"]]
    harness.check("both frames are read, each once", frame_list == [1, 2], f"{frame_list}\n{whole_text}")
    harness.check("with no reading error", not parsed["errors"], str(parsed["errors"]))
    harness.check("frame 2 keeps the fact its continuation added",
                  "two thirds fear their bills" in str(parsed["frames"][-1]), str(parsed["frames"][-1]))
