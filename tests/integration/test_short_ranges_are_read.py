"""A chapter and a summary that cite short ranges (`[F40.1-42.3]`) and a semicolon bracket (`[F40.1; S0300]`), run
through the real chapter and summary steps on a fixture run (DEFECTS 770, 771). Made data: an invented AcmeSync go-live,
invented names."""

from support import frame_batch_fixtures
from support import harness

from models.attempt_request import AttemptRequest
from services import chain_dispatch_service, document_file_service

KNOWN = ["F40.1", "F40.2", "F41.1", "S0300", "F42.1", "F42.3"]
DRAFT = "### Gateway restarts (T04.1)\n\nThe Gateway restarts twice before the AcmeSync go-live [F40.1-42.3].\n"


def _build_request(job_kind: str,
                   inputs: dict) -> AttemptRequest:
    ctx = frame_batch_fixtures.load_run_context(count=1)

    return AttemptRequest(job_kind=job_kind,
                          attempt=1,
                          repository=ctx.repository,
                          module=ctx.module,
                          paths=ctx.paths,
                          ignore=ctx.ignore,
                          inputs=inputs)


def test_a_chapter_s_short_range_cites_every_note_between_its_ends_defect():
    # The defect: "[F40.1-42.3]" was stored as "[F40.1-F42.3]", which names no note. The fix: the chapter step writes
    # the short range in full before it writes the range out from the request's notes.
    request = _build_request(job_kind="chapter",
                             inputs={"slug": "chapter-04-text",
                                     "sections": [{"slug": "heading-004-1", "topicId": "T04.1", "entryIds": KNOWN}]})
    chain_dispatch_service._write_chapter(request, {"markdown": DRAFT})
    section = document_file_service.build_section_path(request.paths, "heading-004-1").read_text(encoding="utf-8")
    harness.check("the section cites the four frame notes between the range's ends",
                  "[F40.1, F40.2, F41.1, F42.1, F42.3]" in section, section)


def test_a_summary_s_short_range_and_semicolon_bracket_become_its_sources_defect():
    # The defect: a summary sentence citing "[F40.1-42.3]" or "[F40.1; S0300]" kept the bracket and cited nothing.
    # The fix: the summary step writes short ranges and semicolons in full before it reads the ids.
    request = _build_request(job_kind="summary", inputs={"knownEntryIds": KNOWN})
    chain_dispatch_service._write_summary(request, {"title": "AcmeSync go-live", "summary": [
        {"text": "The Gateway restarts twice before the go-live [F40.1-42.3].", "entry_ids": []},
        {"text": "Jonas watches the restarts [F40.1; S0300].", "entry_ids": []}]})
    written = document_file_service.read_summary(request.paths)["summary"]
    harness.check("the short range cites every frame note between its ends",
                  written[0]["entry_ids"] == ["F40.1", "F40.2", "F41.1", "F42.1", "F42.3"], str(written[0]))
    harness.check("the semicolon bracket cites both sources", written[1]["entry_ids"] == ["F40.1", "S0300"],
                  str(written[1]))
    harness.check("no bracket is left in either sentence", all("[" not in claim["text"] for claim in written),
                  str(written))
