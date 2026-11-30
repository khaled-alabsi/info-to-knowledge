"""A PDF read as text only, its paragraphs written by the real phase 2 step and its document published by the real
phase 4 step, then the published folder's files read for a web address's token (DEFECTS 762). Made data: an invented
two-line text, one line holding a sign-in address with a token."""

from support import frame_batch_fixtures
from support import harness

from graph.nodes import prepare_speech_node
from graph.nodes import write_document_node
from models import output_contract

_SECRET = "Zq81secretvalue"


def test_a_text_only_pdf_s_published_files_hold_no_address_secret_defect():
    # The defect: the document hid the token of a sign-in address, and both provenance files beside it kept it whole.
    # The fix: every file the conversion writes holds the address with its token hidden.
    ctx = frame_batch_fixtures.load_run_context(count=1)
    lines = [{"id": "S0001", "start": 0.0, "end": 1.0, "text": "## Signing in to AcmeSync"},
             {"id": "S0002", "start": 1.0, "end": 2.0,
              "text": f"Jonas signs in at https://acmesync.example/login?token={_SECRET} each morning."}]
    prepare_speech_node._write_pdf_paragraphs(ctx, lines)
    update = write_document_node._write_converted_document(ctx, False)
    written = [path for path in ctx.paths.output_root.rglob("*") if path.is_file() and path.suffix in (".md", ".json")]
    holding = [str(path.relative_to(ctx.paths.output_root)) for path in written
               if _SECRET in path.read_text(encoding="utf-8") and path.name != output_contract.SPEECH_FILE]
    harness.check("the conversion is published", update.get("phases", {}).get("finalize") == "complete", str(update))
    harness.check("no file it wrote holds the token", holding == [], str(holding))
