"""A slide frame rendered with two boxes and one long line under them, made into a recording and handled by the real
frame tools with invented notes: replacing it by the notes' diagram of the two boxes is handed back, the long line
named (DEFECTS 763). Made data: the rendered slide and its notes, invented names."""

import tempfile
from pathlib import Path

import cv2
import numpy

from support import harness

from cases import test_illustration_actions as action_cases
from services import illustration_action_service

_LONG_LINE = "Refunds over the partner limit are held for Jonas to approve by Friday"


def _render_slide() -> numpy.ndarray:
    """A white 1920 x 1080 slide: two boxes, Gateway and Billing, an arrow between them, the long line under them."""

    slide = numpy.full((1080, 1920, 3), 255, numpy.uint8)
    for left, name in ((300, "Gateway"), (1200, "Billing")):
        cv2.rectangle(slide, (left, 300), (left + 420, 480), (0, 0, 0), 4)
        cv2.putText(slide, name, (left + 60, 410), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 4)
    cv2.arrowedLine(slide, (720, 390), (1200, 390), (0, 0, 0), 4)
    cv2.putText(slide, _LONG_LINE, (120, 760), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 0), 3)

    return slide


def test_a_slide_s_long_line_keeps_its_frame_from_a_diagram_replacement_defect():
    # The defect: the outline's quoted lines were read with a pattern of 4 to 60 characters, so the 70-character line
    # was never named and the slide was replaced by the boxes' diagram alone. The fix: every quoted line is read.
    paths, _ = action_cases._build_run(Path(tempfile.mkdtemp()))
    slide = _render_slide()
    video = paths.output_root / "slide.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 5, (1920, 1080))
    for _ in range(10):
        writer.write(slide)
    writer.release()
    cv2.imwrite(str(paths.output_root / "frames" / "frame-000.jpg"), cv2.resize(slide, (960, 540)))
    context, store = action_cases._build_context(paths, video), action_cases._build_store()
    context.frames["frame-000"]["record"] = {
        "diagram": 'flowchart LR\n    A["Gateway"] --> B["Billing"]',
        "screen": f'- slide: white\n  - box "Gateway"\n  - box "Billing"\n  - text "{_LONG_LINE}"'}
    illustration_action_service.run_action(context, store, "look", {"frame": "frame-000"})
    result = illustration_action_service.run_action(context, store, "replace_with_diagram", {
        "frame": "frame-000", "reason": "the diagram keeps both boxes and the arrow"})
    harness.check("the replacement is not recorded", not store.get("diagramReplacements"), result.text)
    harness.check("the long line is named", _LONG_LINE in result.text, result.text)
