"""A made clip with a meeting tool's transcript beside it that cannot be read (its read permission taken away), run
through phase 1: only the transcription step turned an error into a failed phase, so the read error went up out of the
node, the progress stage stayed "running" and no failed phase was recorded (DEFECTS 748)."""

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


def test_an_unreadable_provided_transcript_fails_phase_1_defect():
    # A transcript beside the recording that could not be read ended the run with a traceback
    # Now phase 1 is recorded failed and the node returns, as for a failed transcription
    clip = media_fixtures.build_clip(is_with_audio=True)
    provided = clip.with_suffix(".vtt")
    provided.write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nHallo Welt\n", encoding="utf-8")
    provided.chmod(0)
    ctx = _load_run_context(clip)
    audio = app_config.settings.audio
    previous = (audio.engine, audio.diarization.is_on, faster_whisper_client.MODEL_FACTORY)
    audio.engine, audio.diarization.is_on = faster_whisper_client.ENGINE_NAME, False
    faster_whisper_client.set_model_factory(media_fixtures.FakeWhisperModel)
    try:
        update = transcribe_audio_node.produce_transcript_node(
            graph_state.new_run_state(TRANSCRIBE, max(output_contract.PHASE_FILES)), {"configurable": {"ctx": ctx}})
    except OSError as exc:
        update = {"raised": f"{type(exc).__name__}: {exc}"}
    finally:
        provided.chmod(0o644)
        faster_whisper_client.set_model_factory(previous[2])
        audio.engine, audio.diarization.is_on = previous[0], previous[1]
    harness.check("phase 1 is recorded failed, nothing raised", update.get("phases", {}).get("transcribe") == "failed",
                  str(update))
    harness.check("the run store says failed too", ctx.store.get_phase("transcribe") == "failed",
                  str(ctx.store.get_phase("transcribe")))
