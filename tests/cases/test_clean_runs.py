"""Clean, the Manager tab's tool: a done run's recording and run files deleted on request, its output (the published
document, its versions, the records the page shows it by) never; the recording's fingerprint kept, so the same
recording is still refused as processed once. The recording is a short video made by ffmpeg."""

from __future__ import annotations

from pathlib import Path

from support import harness

from models import output_contract
from models.run_paths import RunPaths
from services import document_folder_service
from services import recording_hash_service
from services import run_cleaning_service
from services import run_recording_service
from services import run_status_service

from cases import test_compress_videos_batch as batch_tests


def _publish(run_folder: Path) -> Path:
    """Phase 4's document and its published folder, a frame, a call log and a phase 7 version in the run folder; the
    published document's path."""

    paths = RunPaths(repository=run_folder, module=run_folder.name, output_root_override=run_folder)
    paths.summary.write_text("# Gateway review\n\nThe gateway refunds within a day.\n", encoding="utf-8")
    published = document_folder_service.build_document_dir(paths)
    (published / "resources").mkdir(parents=True)
    document = published / f"{published.name}.md"
    document.write_text("# Gateway review\n", encoding="utf-8")
    (published / "resources" / "figure-01.png").write_bytes(b"png")
    (published / output_contract.DOCUMENT_PROVENANCE_FILE).write_text("{}", encoding="utf-8")
    (run_folder / "frames").mkdir()
    (run_folder / "frames" / "frame-001.jpg").write_bytes(b"jpg" * 1000)
    (run_folder / "02_frames.json").write_text("{}", encoding="utf-8")
    (run_folder / "run-tags.json").write_text('["demo"]', encoding="utf-8")
    log = next((run_folder / output_contract.RUNS_DIR_NAME).iterdir())
    (log / "calls.jsonl").write_text("{}\n", encoding="utf-8")
    (run_folder / "07_reshaping").mkdir()
    (run_folder / "07_reshaping" / "before.md").write_text("# before\n", encoding="utf-8")
    (run_folder / "07_reshaping" / "batches.json").write_text("{}", encoding="utf-8")

    return document


def test_clean_deletes_the_recording_and_run_files_and_keeps_the_document():
    def check(root: Path) -> None:
        run = batch_tests._build_run(root, "gateway-review", "Gateway review.mp4", is_kept=True)
        document = _publish(run)
        sha256 = recording_hash_service.compute_recording_hash(run_recording_service.find_stored_recording(run))
        rows = run_cleaning_service.list_runs()
        harness.check("the done run is listed with what each part frees",
                      len(rows) == 1 and rows[0]["recording_bytes"] > 0 and rows[0]["run_files_bytes"] > 0, str(rows))

        answer = run_cleaning_service.clean_runs([run], [run_cleaning_service.RECORDING_PART,
                                                         run_cleaning_service.RUN_FILES_PART])
        harness.check("bytes were freed and no run left out", answer["freed_bytes"] > 0 and not answer["left_out"], str(answer))
        harness.check("the recording is gone", not (run / "recording").exists(), str(list(run.iterdir())))
        harness.check("the frames, the frames file, the call log and phase 7's working file are gone",
                      not (run / "frames").exists() and not (run / "02_frames.json").exists()
                      and not any(run.glob("logs/*/calls.jsonl")) and not (run / "07_reshaping" / "batches.json").exists(),
                      str(sorted(path.relative_to(run).as_posix() for path in run.rglob("*"))))
        harness.check("the published document, its figure, phase 4's document, the version before phase 7, the tags and "
                      "the run record stay",
                      document.is_file() and (document.parent / "resources" / "figure-01.png").is_file()
                      and (run / output_contract.SUMMARY_FILE).is_file() and (run / "07_reshaping" / "before.md").is_file()
                      and (run / "run-tags.json").is_file() and any(run.glob("logs/*/run.json")),
                      str(sorted(path.relative_to(run).as_posix() for path in run.rglob("*"))))
        harness.check("the run still lists as done with its document",
                      [row["name"] for row in run_status_service.list_run_folders() if row.get("has_document")]
                      == ["gateway-review"], str(run_status_service.list_run_folders()))
        harness.check("the deleted recording is still found as processed by this run",
                      recording_hash_service.find_done_run(sha256) == {"root": "output", "name": "gateway-review"},
                      str(recording_hash_service.find_done_run(sha256)))

    batch_tests._with_made_runs(check)


def test_clean_deletes_only_the_part_asked_and_a_video_still_in_the_inbox():
    def check(root: Path) -> None:
        run = batch_tests._build_run(root, "gateway-review", "Gateway review.mp4", is_kept=False)
        _publish(run)
        run_cleaning_service.clean_runs([run], [run_cleaning_service.RECORDING_PART])
        harness.check("the video in the inbox is deleted", not (root / "inbox" / "Gateway review.mp4").exists(),
                      str(list((root / "inbox").iterdir())))
        harness.check("the run files stay when only the recording was asked", (run / "frames" / "frame-001.jpg").is_file(),
                      str(list(run.iterdir())))

    batch_tests._with_made_runs(check)
