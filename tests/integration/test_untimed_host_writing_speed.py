"""The steps table's writing speed was empty for every call to a llama-server host: its OpenAI answer streams the reply
and counts its tokens, but reports no reading or writing time, so the call record held none. A stand-in server streaming
the way llama-server does (pieces of text, then the token counts, no times) answers the program's real chat client
through the real streamed call; the record now holds the reading up to the first piece and the writing after it, and the
steps table turns them into a speed."""

import json
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from langchain_core.messages import HumanMessage

from support import harness

from chains import chain_runner
from services import call_log_service
from services import call_record_service
from services import document_step_history_service
from services.openai_compatible_client import OpenAICompatibleChatModel

PIECE_COUNT = 3000                                            # enough pieces that the writing takes a measurable time


def _build_stream_body() -> bytes:
    """The answer as llama-server streams it: one piece a word, then the counts, then the end mark; no time anywhere."""

    # each piece its own word, so the loop check reads no repeating
    pieces = [{"choices": [{"index": 0, "delta": {"content": f"AcmeSync{number} "}, "finish_reason": None}]}
              for number in range(PIECE_COUNT)]
    pieces.append({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    pieces.append({"choices": [], "usage": {"prompt_tokens": 1000, "completion_tokens": PIECE_COUNT,
                                            "total_tokens": 1000 + PIECE_COUNT}})
    lines = [f"data: {json.dumps({'id': 'c1', 'object': 'chat.completion.chunk', 'model': 'stand-in', **piece})}\n\n"
             for piece in pieces]

    return ("".join(lines) + "data: [DONE]\n\n").encode("utf-8")


class _StreamingHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        body = _build_stream_body()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,
                    format: str,
                    *args: object) -> None:
        return


def test_a_streamed_call_to_a_host_reporting_no_times_gets_a_writing_speed_defect():
    # The writing speed was empty for every llama-server call; the program now times the writing from the stream's first piece
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StreamingHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    run = Path(tempfile.mkdtemp()) / "AcmeSync-weekly"
    run_dir = run / "logs" / "2026-11-29_01-00"
    run_dir.mkdir(parents=True)
    model = OpenAICompatibleChatModel(model="stand-in", base_url=f"http://127.0.0.1:{server.server_address[1]}/v1",
                                      api_key="not-needed", stream_usage=True, timeout=30)
    call_record_service.set_place(run_dir=run_dir, phase="finalize", slug="chapter-01-text")
    try:
        chain_runner.read_streamed_reply(model=model, messages=[HumanMessage(content="Write about Jonas.")])
    finally:
        call_record_service.clear_place()
        server.shutdown()
    row = call_log_service.read_call_metrics(run_dir)[0]
    harness.check("the call's tokens and both times are recorded",
                  row["outputTokens"] == PIECE_COUNT and row["promptDurationS"] is not None
                  and row["outputDurationS"] is not None, str(row))
    totals = document_step_history_service._compute_call_totals(run)
    speed = document_step_history_service._compute_writing_speed(totals["chapter-01-text"])
    harness.check("the step gets a writing speed", speed is not None and speed > 0, str(totals))
