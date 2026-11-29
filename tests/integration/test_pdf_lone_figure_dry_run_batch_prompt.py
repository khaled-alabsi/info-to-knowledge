"""A PDF made for the tests (tests/resources/pdf/build_boxed_text_pdf.py), read as text only: phase 1 reads it, phase 2
cuts its figures as frames (`pdf_source_service.render_figures`), and its last figure alone is left in phase 3's queue.
A dry run of phase 3 rendered the single frame's prompt for it, while the real call sends a PDF's lone figure as a
batch, with its account and critique (DEFECTS 489): the dry run showed a prompt no call sends (DEFECTS 752)."""

import importlib.util
from pathlib import Path

from support import fakes
from support import frame_batch_fixtures
from support import harness

from graph import graph_state
from graph.nodes import process_frames_node
from models import output_contract
from services import pdf_source_service
from services import phase_file_service

BUILDER = Path(__file__).resolve().parents[1] / "resources" / "pdf" / "build_boxed_text_pdf.py"


def _build_pdf(folder: Path) -> Path:
    spec = importlib.util.spec_from_file_location("build_boxed_text_pdf", BUILDER)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)

    return builder.build(folder / "boxed-text.pdf")


def test_a_dry_run_of_a_made_pdf_s_lone_figure_renders_the_batch_prompt_defect():
    # The dry run of a lone figure rendered the single frame's prompt, which the real call never sends
    # Now it renders the batch prompt, as the real call does
    model = fakes.scripted(fakes.says("never asked"))
    ctx = frame_batch_fixtures.load_run_context(model, count=1)
    pdf = _build_pdf(ctx.paths.output_root)
    transcript, _removed = pdf_source_service.build_page_transcript(pdf, is_read_as_pages=False)
    figures = pdf_source_service.render_figures(pdf, transcript, ctx.paths.output_root / "frames")
    harness.check("phase 2 cut the made PDF's figures", len(figures) >= 1, str(figures))
    last = {**figures[-1], "slug": "frame-000", "index": 0}
    frames = phase_file_service.read_phase_file(ctx.paths, 2)
    phase_file_service.write_phase_file(ctx.paths, 2, {**frames, "medium": output_contract.PDF_TEXT_ONLY_MEDIUM,
                                                       "items": [last]})
    state = {**graph_state.new_run_state(3, 3, is_dry_run=True), "queue": ["frame-000"]}
    update = process_frames_node.process_frames_node(state, {"configurable": {"ctx": ctx}})
    rendered = sorted(path.name for path in (ctx.run_dir / "dry-run" / "frames_processing").iterdir())
    harness.check("no model is called", model.call_count == 0 and update == {"cursor": 1},
                  f"{update} calls={model.call_count}")
    harness.check("the lone figure's batch prompt is rendered", rendered == ["frames-000-000"], str(rendered))
