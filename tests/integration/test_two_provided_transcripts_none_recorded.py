"""A made clip beside two meeting-tool transcripts in two languages (`<clip>.de.vtt` and `<clip>.en.vtt`), run through
phase 1: the first by name, the German one, was recorded as the meeting's transcript and its agreement with the
speech computed against it (DEFECTS 749)."""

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


def test_two_transcripts_beside_a_recording_record_none_defect():
    # The German of two transcripts was recorded as the meeting's, the first by name
    # Now a transcript is recorded only when exactly one fits the recording
    clip = media_fixtures.build_clip(is_with_audio=True)
    for language, text in (("de", "Hallo Welt"), ("en", "Hello world")):
        clip.with_name(f"{clip.stem}.{language}.vtt").write_text(
            f"WEBVTT\n\n00:00.000 --> 00:01.000\n{text}\n", encoding="utf-8")
    ctx = _load_run_context(clip)
    audio = app_config.settings.audio
    previous = (audio.engine, audio.diarization.is_on, faster_whisper_client.MODEL_FACTORY)
    audio.engine, audio.diarization.is_on = faster_whisper_client.ENGINE_NAME, False
    faster_whisper_client.set_model_factory(media_fixtures.FakeWhisperModel)
    try:
        update = transcribe_audio_node.produce_transcript_node(
            graph_state.new_run_state(TRANSCRIBE, max(output_contract.PHASE_FILES)), {"configurable": {"ctx": ctx}})
    finally:
        faster_whisper_client.set_model_factory(previous[2])
        audio.engine, audio.diarization.is_on = previous[0], previous[1]
    written = phase_file_service.read_phase_file(ctx.paths, TRANSCRIBE)
    harness.check("phase 1 completes", update["phases"]["transcribe"] == "complete", str(update))
    harness.check("no transcript is recorded for the recording", "providedTranscript" not in written,
                  str(written.get("providedTranscript")))
