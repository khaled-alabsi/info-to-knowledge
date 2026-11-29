"""A made clip with no sound track, run through phase 1 with diarization switched on: the transcript's record said
diarization was "done" with no speakers, though no model was asked, so a reader of `01_transcript.json` could not tell
"nothing to place speakers on" from "placed none" (DEFECTS 747)."""

import logging
import tempfile
from pathlib import Path

from support import harness
from support import media_fixtures

import config as app_config
from graph import graph_state
from graph.nodes import transcribe_audio_node
from models import output_contract
from models.run_context import RunContext
from models.run_identity import RunIdentity
from models.run_paths import RunPaths
from services import diarization_service
from services import faster_whisper_client
from services import phase_file_service
from services import run_paths_service
from services.ignore_list_service import IgnoreList
from services.run_store_service import RunStore

TRANSCRIBE = output_contract.PHASE_NUMBERS["transcribe"]


def _load_run_context(video: Path) -> RunContext:
    tmp = Path(tempfile.mkdtemp())
    paths = RunPaths(repository=video.parent, module=video.name, output_root_override=tmp / "out")
    run_paths_service.ensure_run_paths(paths)
    run_dir = tmp / "run"
    run_dir.mkdir()
    store = RunStore.create(run_dir / "run.json",
                            RunIdentity(run_id="t", repository=str(video.parent), module=video.name,
                                        output_root=str(paths.output_root)), budgets={}, models=[])

    return RunContext(repository=video.parent, module=video.name, paths=paths, store=store, run_dir=run_dir,
                      log=logging.getLogger("test"), ignore=IgnoreList())


def test_a_silent_video_s_diarization_is_recorded_skipped_defect():
    # A silent video's diarization was recorded "done", though pyannote never ran
    # Now the record says "skipped" with its reason, and the model is never loaded
    ctx = _load_run_context(media_fixtures.build_clip(is_with_audio=False))
    asked = []
    audio = app_config.settings.audio
    previous = (audio.engine, audio.diarization.is_on, faster_whisper_client.MODEL_FACTORY)
    audio.engine, audio.diarization.is_on = faster_whisper_client.ENGINE_NAME, True
    faster_whisper_client.set_model_factory(media_fixtures.FakeWhisperModel)
    previous_loader = diarization_service.set_pipeline_loader(lambda settings, device: asked.append(device))
    try:
        update = transcribe_audio_node.produce_transcript_node(
            graph_state.new_run_state(TRANSCRIBE, max(output_contract.PHASE_FILES)), {"configurable": {"ctx": ctx}})
    finally:
        diarization_service.set_pipeline_loader(previous_loader)
        faster_whisper_client.set_model_factory(previous[2])
        audio.engine, audio.diarization.is_on = previous[0], previous[1]
    written = phase_file_service.read_phase_file(ctx.paths, TRANSCRIBE)
    harness.check("phase 1 completes", update["phases"]["transcribe"] == "complete", str(update))
    harness.check("the record says skipped, with its reason",
                  written["diarization"]["status"] == "skipped" and bool(written["diarization"].get("reason")),
                  str(written["diarization"]))
    harness.check("and no model was loaded", asked == [], str(asked))
