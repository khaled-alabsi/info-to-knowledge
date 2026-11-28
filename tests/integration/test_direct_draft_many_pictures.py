"""A Fast run's draft that places 39 pictures, as one on the gpu-box did, run through the real phase 4 of the direct-draft
workflow on a real short video with the real frame tools. One conversation was handed all 39 pictures and the summary
at once, and its first reply thought for over an hour before its first tool call. Each conversation must now hold at
most `picturesPerConversation` pictures with their frames, every picture in exactly one, and the last call the outline
alone."""

from langchain_core.messages import AIMessage

from support import harness
from cases import test_direct_draft as draft_cases
import config
from services import direct_draft_batch_service

_PICTURES = 39


def test_a_draft_of_39_pictures_is_finished_a_few_pictures_a_conversation_defect():
    # Phase 4 sent the 39 pictures and the summary in one request, and the gpu-box's model thought for over an hour on it
    # The pictures now go 5 to a short conversation, then one small call submits the title, summary and agenda
    ctx = draft_cases._make_run(10)
    chapters = []
    for chapter in range(13):
        pictures = "".join(f"{{{{frame-00{(chapter * 3 + step) % 10}: Screen {chapter * 3 + step + 1}}}}}\n\n"
                           for step in range(3))
        chapters.append(f"## Topic {chapter + 1}\n\nWhat the team showed in part {chapter + 1}.\n\n{pictures}")
    direct_draft_batch_service.build_draft_path(ctx.paths).write_text(
        "# Draft of Gateway-demo.mp4\n\n" + "".join(chapters), encoding="utf-8")
    submit = {"title": "Gateway walkthrough", "summary": ["The team walked through the gateway."], "agenda": [],
              "changes": []}
    groups = -(-_PICTURES // config.settings.video.direct_draft.pictures_per_conversation)
    replies = [AIMessage(content="", tool_calls=[{"name": "finish_picture", "args": {}, "id": f"finish-{number}"}])
               for number in range(groups)]
    model = draft_cases._ScriptedModel([*replies, draft_cases._call("submit_outline", submit, 99)])
    update = draft_cases._run_phase_4(ctx, model)
    shown = [" ".join(str(part) for part in call[1].content) for call in model.calls[:-1]]
    counts = [text.count("picture frame-") for text in shown]
    harness.check("8 conversations of at most 5 pictures, then the submit, and the phase completes",
                  update == {"phases": {"finalize": "complete"}} and groups == 8 and len(model.calls) == groups + 1,
                  str(update))
    harness.check("each conversation names at most 5 picture lines with one frame each, and every picture once",
                  max(counts) <= 5 and sum(counts) == _PICTURES
                  and all(draft_cases._count_images(call[1]) == count for call, count in zip(model.calls, counts))
                  and all(f"Screen {number}}}" in " ".join(shown) or f"Screen {number}`" in " ".join(shown)
                          for number in range(1, _PICTURES + 1)), str(counts))
    harness.check("the last call carries no frame and is offered the submit alone",
                  draft_cases._count_images(model.calls[-1][1]) == 0 and model.tool_sets[-1] == ["submit_outline"],
                  str(model.tool_sets))
    harness.check("the document is published under the submitted title",
                  ctx.paths.summary.read_text(encoding="utf-8").startswith("# Gateway walkthrough\n"))
