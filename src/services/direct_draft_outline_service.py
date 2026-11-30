"""Phase 4 of a direct-draft video run (the Fast speed's workflow): phase 4's model finishes the draft phase 3 wrote
(`03_draft.md`) in small steps, and the program builds the document from their answers.

First, the pictures the draft places go a few at a time (`video.directDraft.picturesPerConversation`) into short
conversations of their own: the model is shown each picture's frame, caption and section, and cuts, marks and masks
the part the reader needs (the quality workflow's frame tools, carried out by the same code), then finishes. Each
finished group is kept in `04_writing/direct-draft-pictures.json`, so a resume goes on with the next one. A picture line whose frame was not cut
is left out. Then one small call is shown the draft as an outline only (each section's id and heading, the first line of
its text) and submits the title, the summary, the agenda and the heading changes (`schemas/direct_draft_outline.py`).
The program applies the heading changes, puts each cut where its picture line stood, builds the summary, the agenda and
the table of contents, and publishes the folder as a quality run's is. The submitted answer is kept in
`04_writing/direct-draft-outline.json`, so a resume builds the document again without asking. Nothing the model wrote
is checked.

One conversation used to do all of it: shown 39 pictures and asked for the summary too, its first reply thought for
over an hour toward a 32,768-token limit before its first tool call, on a 4 GB card writing 16 tokens a second.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from pydantic import BaseModel, ValidationError

import config
from chains import chain_runner
from models import output_contract
from models.draft_section_spec import DraftSectionSpec
from models.illustration_context import IllustrationContext
from models.run_context import RunContext
from models.run_paths import RunPaths
from prompts import system_prompt_builder
from schemas import direct_draft_outline
from schemas import illustration_actions
from services import call_log_service
from services import call_record_service
from services import chat_model_service
from services import direct_draft_batch_service
from services import document_file_service
from services import document_folder_service
from services import fast_turn_service
from services import illustration_action_service
from services import ingesting_profile_service
from services import phase_file_service
from services import run_tags_service
from services import write_conversation_service
from utils import chain_response_utils
from utils import document_block_utils
from utils import document_heading_utils
from utils import document_text_utils
from utils import draft_structure_utils
from utils import json_store_utils
from utils import message_content_utils

__all__ = ["PHASE", "PROMPT_PHASE", "PICTURE_PROMPT_PHASE", "SUBMIT_TOOL", "FINISH_PICTURE_TOOL", "FRAME_TOOLS",
           "STAGE_PICTURES", "STAGE_OUTLINE", "OUTLINE_STEP", "list_steps",
           "set_model_factory", "build_outline_path", "build_pictures_path", "build_tool_specs",
           "build_picture_tool_specs", "build_messages", "build_picture_messages", "build_document", "write_document"]

PHASE = "finalize"
# The instructions' entries in `agent-context/context_map.json`: the last call's, and each picture's
PROMPT_PHASE = "direct_draft_finish"
PICTURE_PROMPT_PHASE = "direct_draft_picture"
SUBMIT_TOOL = "submit_outline"
FINISH_PICTURE_TOOL = "finish_picture"
# The quality workflow's frame tools a picture's conversation is offered: it looks at a frame, cuts the picture, and
# marks or masks it
FRAME_TOOLS = ("look", "cut", "mark", "mask", "undo_cut")
_ASK_FOR_SUBMIT = f"Call `{SUBMIT_TOOL}` with the title, the summary, the agenda and the heading changes."
_ASK_FOR_FINISH = (f"Cut the picture with the frame tools, or call `{FINISH_PICTURE_TOOL}` when it is cut, or to leave "
                   f"it out.")
# What a call that never submitted leaves the document with: the draft as it was written, under the recording's name
_NOTHING_SUBMITTED = "the calls ran out before {tool} was called; the draft is published as written, under the recording's name"
# A tool answer's longest text kept in the panel's step
_STEP_RESULT_CHARS = 2_000
# Phase 4's two stages on the page, and the last call's step: a Fast run has none of the Quality workflow's steps
STAGE_PICTURES = "picture cuts"
STAGE_OUTLINE = "title, summary and agenda"
OUTLINE_STEP = "title-summary-agenda"

MODEL_FACTORY: Callable[[str], Any] = chat_model_service.get_named_model


def set_model_factory(factory: Callable[[str], Any]) -> Callable[[str], Any]:
    """The test seam: a suite never needs a model host. Returns the factory it replaced."""

    global MODEL_FACTORY
    previous, MODEL_FACTORY = MODEL_FACTORY, factory

    return previous


def build_outline_path(paths: RunPaths) -> Path:
    return paths.output_root / output_contract.WRITING_DIR_NAME / output_contract.DIRECT_DRAFT_OUTLINE_FILE


def build_pictures_path(paths: RunPaths) -> Path:
    return paths.output_root / output_contract.WRITING_DIR_NAME / output_contract.DIRECT_DRAFT_PICTURES_FILE


def list_steps(paths: RunPaths) -> list[dict[str, str]]:
    """Phase 4's steps as the page counts them, `{"slug", "stage", "step", "status"}`: each group of
    `picturesPerConversation` pictures in the draft's order ("pictures 1 to 5"), then the title, summary and agenda
    call; `accepted` once done, else `waiting`. None before phase 3 has written the draft."""

    if not direct_draft_batch_service.build_draft_path(paths).is_file():
        return []
    count = len(_list_picture_places(_read_sections(paths)))
    path = build_pictures_path(paths)
    finished = set(json_store_utils.read_json(path).get("finished") or []) if path.is_file() else set()
    size = config.settings.video.direct_draft.pictures_per_conversation
    steps = []
    for first in range(1, count + 1, size):
        last = min(first + size - 1, count)
        steps.append({"slug": f"pictures-{first}-{last}", "stage": STAGE_PICTURES, "step": f"pictures {first} to {last}",
                      "status": "accepted" if all(n in finished for n in range(first, last + 1)) else "waiting"})

    return [*steps, {"slug": OUTLINE_STEP, "stage": STAGE_OUTLINE, "step": "title, summary and agenda",
                     "status": "accepted" if build_outline_path(paths).is_file() else "waiting"}]


def _build_tool_spec(name: str,
                     schema: type[BaseModel]) -> dict[str, Any]:
    """One tool as the model sees it: its name, its schema's docstring on one line, its parameters."""

    return {"type": "function", "function": {"name": name, "description": " ".join((schema.__doc__ or "").split()),
                                             "parameters": schema.model_json_schema()}}


def build_tool_specs() -> list[dict[str, Any]]:
    """The last call's one tool, the submit, as the model sees it."""

    return [_build_tool_spec(SUBMIT_TOOL, direct_draft_outline.SubmitOutline)]


def build_picture_tool_specs() -> list[dict[str, Any]]:
    """A picture's tools as the model sees them: the frame tools and the finish."""

    specs = [_build_tool_spec(name, illustration_actions.ACTIONS[name]) for name in FRAME_TOOLS]

    return [*specs, _build_tool_spec(FINISH_PICTURE_TOOL, direct_draft_outline.FinishPicture)]


def _read_sections(paths: RunPaths) -> list[DraftSectionSpec]:
    path = direct_draft_batch_service.build_draft_path(paths)

    return draft_structure_utils.parse_sections(path.read_text(encoding="utf-8") if path.is_file() else "")


def _describe_recording(paths: RunPaths,
                        recording: str) -> str:
    tags = run_tags_service.read_tags(paths.output_root)
    tags_line = f"\nThe owner tagged it: {', '.join(tags)}. Read the tags as a hint of what the recording is.\n" if tags else ""

    return f"The recording is {recording}.{tags_line}"


def build_messages(paths: RunPaths,
                   recording: str) -> list[Any]:
    """The last call's instruction, then the recording's name, its tags and the draft's outline."""

    sections = _read_sections(paths)
    outline = draft_structure_utils.render_outline(sections, config.settings.video.direct_draft.first_line_chars)
    human = (f"## Finish the draft of this recording\n\n{_describe_recording(paths, recording)}\n"
             f"### The draft: {len(sections)} sections\n\n{outline}")

    return [SystemMessage(content=system_prompt_builder.build_system_prompt(PROMPT_PHASE)),
            HumanMessage(content=[{"type": "text", "text": human}])]


def _describe_picture(section: DraftSectionSpec,
                      picture: tuple[str, str],
                      look: Any) -> str:
    """One picture as its conversation is told it: the section it stands in, its picture line, and its frame's look."""

    slug, caption = picture
    heading = f"{'#' * section.level} {section.title}" if section.level else "(text before the first heading)"
    first_line = draft_structure_utils.render_outline([section], config.settings.video.direct_draft.first_line_chars)
    body = "\n".join(first_line.splitlines()[1:2]).strip()

    return (f"### `picture {slug}: {caption}`\n\nIt stands in the section {heading}"
            + (f", which opens: {body}" if body else "") + f"\n\nYou have looked at {slug}; its image follows.\n\n{look.text}")


def build_picture_messages(paths: RunPaths,
                           recording: str,
                           group: list[tuple[DraftSectionSpec, tuple[str, str], Any]]) -> list[Any]:
    """A group's instruction, then the recording, and each picture of the group: the section it stands in, its picture
    line, and its frame as its look showed it, the look's text and then its image."""

    content: list[dict[str, Any]] = [{"type": "text", "text": (
        f"## Cut {len(group)} picture(s) of this recording's document\n\n{_describe_recording(paths, recording)}")}]
    for section, picture, look in group:
        content.append({"type": "text", "text": _describe_picture(section, picture, look)})
        frames = [look.frame_path] if look.frame_path is not None and look.frame_path.is_file() else []
        content += write_conversation_service.encode_tool_frames(frames)

    return [SystemMessage(content=system_prompt_builder.build_system_prompt(PICTURE_PROMPT_PHASE)),
            HumanMessage(content=content)]


def _build_context(ctx: RunContext) -> IllustrationContext:
    """What the frame tools work in: the run's paths, the recording, and the frames phase 2 took."""

    frames_file = phase_file_service.read_phase_file(ctx.paths, output_contract.PHASE_NUMBERS["frames_preparing"])

    return IllustrationContext(paths=ctx.paths, video_path=ctx.paths.repository / ctx.paths.module,
                               frames={item["slug"]: item for item in frames_file.get("items", [])},
                               min_cut_pixels=config.settings.document.min_cut_pixels, chapter="",
                               is_whole_frame_cut_allowed=config.settings.video.direct_draft.is_picture_cut_by_program)


def _run_tool_call(tool_call: dict,
                   context: IllustrationContext,
                   store: dict[str, Any],
                   offered: tuple[str, ...]) -> tuple[str, Path | None, dict | None]:
    """One tool call of a reply, among the `offered` tools: the answer the model is told, the frame it is shown after
    it, and, for a submit or a finish that fits its schema, the arguments it ended with."""

    name, args = str(tool_call.get("name") or ""), tool_call.get("args") or {}
    if name not in offered:
        return f"`{name}` is not offered here; the tools are {', '.join(offered)}.", None, None
    ending = {SUBMIT_TOOL: direct_draft_outline.SubmitOutline, FINISH_PICTURE_TOOL: direct_draft_outline.FinishPicture}
    if name in ending:
        try:
            ended = ending[name].model_validate(args).model_dump()
        except ValidationError as exc:
            return f"Refused: the arguments do not fit {name}: {exc.errors()[0].get('msg', exc)}", None, None

        return "Submitted." if name == SUBMIT_TOOL else "Finished.", None, ended
    result = illustration_action_service.run_action(context, store, name, args)
    document_file_service.write_image_store(context.paths, store)

    return result.text, result.frame_path, None


def _run_conversation(ctx: RunContext,
                      context: IllustrationContext,
                      store: dict[str, Any],
                      model: Any,
                      messages: list[Any],
                      offered: tuple[str, ...],
                      calls: int,
                      ask_again: str) -> dict | None:
    """One conversation: a reply, its tool calls carried out, the frames it asked for shown, until it calls the tool
    that ends it (the submit or a picture's finish); its arguments, or None when `calls` calls were made without it. A
    reply with no tool call is told `ask_again`. Each turn goes to phase 4's panel."""

    for call in range(calls):
        reply = chain_runner.invoke_reply(model=model,
                                          messages=messages)
        messages.append(reply)
        illustration_action_service.mark_looks_seen(store)
        steps, frames, ended = [], [], None
        for tool_call in reply.tool_calls or []:
            answer, frame, accepted = _run_tool_call(tool_call, context, store, offered)
            messages.append(ToolMessage(content=answer, tool_call_id=tool_call.get("id") or str(tool_call.get("name"))))
            frames += [frame] if frame is not None and frame.is_file() else []
            ended = accepted if accepted is not None else ended
            args = tool_call.get("args") or {}
            steps.append({"call": call, "tool": str(tool_call.get("name") or ""),
                          "summary": str(args.get("frame") or args.get("cut") or ""),
                          "args": json.dumps(args, ensure_ascii=False), "result": answer[:_STEP_RESULT_CHARS]})
        fast_turn_service.append_turn(output_root=ctx.paths.output_root,
                                      slug=output_contract.FAST_DOCUMENT_SLUG,
                                      turn={"call": call, "thinking": message_content_utils.read_reasoning(reply),
                                            "text": message_content_utils.read_message_text(reply.content),
                                            "steps": steps})
        if ended is not None:
            return ended
        if frames:
            messages.append(HumanMessage(content=[{"type": "text", "text": "The frame you asked for:"},
                                                  *write_conversation_service.encode_tool_frames(frames)]))
        if not reply.tool_calls:
            messages.append(HumanMessage(content=ask_again))

    return None


def _list_picture_places(sections: list[DraftSectionSpec]) -> list[tuple[DraftSectionSpec, tuple[str, str]]]:
    """Every picture the draft places, in the draft's order, with the section it stands in."""

    return [(section, picture) for section in sections for picture in draft_structure_utils.list_pictures(section)]


def _bind_thinking(model: Any) -> Any:
    """`model` asked to think nothing unless `video.directDraft.isThinkingOn` says it may."""

    return model if config.settings.video.direct_draft.is_thinking_on else chat_model_service.bind_no_thinking(model)


def _run_whole_frame_cuts(context: IllustrationContext,
                      store: dict[str, Any],
                      pictures: list[tuple[str, str]]) -> dict:
    """Each picture cut by the program as its frame's whole screen area, from the look just made, with no model call;
    a cut the frame tool refuses (an empty frame) leaves that picture out. The finish's arguments: the refused ones."""

    illustration_action_service.mark_looks_seen(store)
    left_out = []
    for slug, _ in pictures:
        look = store["looks"][slug]
        cut = illustration_action_service.run_action(context, store, "cut", {
            "frame": slug, "rect": [0, 0, int(look["width"]), int(look["height"])], "margin": 0})
        if cut.is_refused or not cut.text.startswith("cut-"):
            left_out.append(f"{slug}: {cut.text[:120]}")

    return {"reason": "; ".join(left_out)}


def _run_picture_conversations(ctx: RunContext,
                  recording: str,
                  context: IllustrationContext,
                  store: dict[str, Any],
                  model_name: str) -> None:
    """The draft's pictures not finished before, `picturesPerConversation` at a time in the draft's order, each group in
    a short conversation of its own: shown each picture's frame, it cuts the pictures and finishes. Each finished
    group's pictures are written at once, so a resume goes on with the next group."""

    places = _list_picture_places(_read_sections(ctx.paths))
    path = build_pictures_path(ctx.paths)
    finished = set(json_store_utils.read_json(path).get("finished") or []) if path.is_file() else set()
    settings = config.settings.video.direct_draft
    model = (None if settings.is_picture_cut_by_program
             else _bind_thinking(MODEL_FACTORY(model_name).bind_tools(build_picture_tool_specs())))
    waiting = [number for number in range(1, len(places) + 1) if number not in finished]
    size = settings.pictures_per_conversation
    for numbers in [waiting[start:start + size] for start in range(0, len(waiting), size)]:
        illustration_action_service.clear_last_call(store)
        group, refused = [], []
        for number in numbers:
            section, picture = places[number - 1]
            look = illustration_action_service.run_action(context, store, "look", {"frame": picture[0]})
            (refused if look.is_refused else group).append((section, picture, look))
        started = time.monotonic()
        ended = None
        if settings.is_picture_cut_by_program:
            ended = _run_whole_frame_cuts(context, store, [picture for _, picture, _ in group])
        document_file_service.write_image_store(context.paths, store)
        if group and not settings.is_picture_cut_by_program:
            messages = build_picture_messages(ctx.paths, recording, group)
            ended = _run_conversation(ctx, context, store, model, messages, (*FRAME_TOOLS, FINISH_PICTURE_TOOL),
                                      settings.picture_calls, _ASK_FOR_FINISH)
        outcome = "finished" if ended is not None else f"not finished within {settings.picture_calls} calls"
        unseen = f"; {len(refused)} frame(s) could not be looked at" if refused else ""
        ctx.log.info(f"phase 4: pictures {numbers[0]} to {numbers[-1]} of {len(places)} {outcome}{unseen}, "
                     f"{time.monotonic() - started:.0f} s")
        if ended is None:
            continue
        finished.update(numbers)
        json_store_utils.write_json(path, {"finished": sorted(finished)})


def _list_cut_files(store: dict[str, Any]) -> dict[str, list[str]]:
    """The files of the cuts still in use, by the frame each was cut from, each frame's cuts in the order they were made."""

    live = document_file_service.list_cuts_in_use(store)
    ordered = sorted(live.items(), key=lambda item: int(item[0].rsplit("-", 1)[1]))
    files: dict[str, list[str]] = {}
    for _, cut in ordered:
        files.setdefault(str(cut.get("frame") or ""), []).append(str(cut["file"]))

    return files


def _move_headings_down(sections: list[DraftSectionSpec]) -> None:
    """Chapters are `##` in the document, under its `#` title: a draft whose headings start at `#` moves down one level."""

    levels = [section.level for section in sections if section.level]
    if levels and min(levels) < 2:
        for section in sections:
            section.level = min(section.level + 1, 6) if section.level else 0


def _render_summary(summary: list[str],
                    heading: str) -> list[str]:
    """The summary: its first sentence, the conclusion, as a paragraph, and the rest as a list."""

    lines = [line.strip() for line in summary if line.strip()]
    if not lines:
        return []
    rest = [f"- {line}" for line in lines[1:]]

    return [f"## {heading}", "", lines[0], "", *rest, *([""] if rest else [])]


def _render_agenda(agenda: list[dict],
                   sections: dict[str, DraftSectionSpec],
                   anchors: dict[str, str],
                   heading: str) -> list[str]:
    """One numbered line for each chapter the answer names, linked to its heading. A line naming a heading the draft no
    longer has is left out."""

    kept = [(sections[line["heading"].strip().upper()], str(line.get("text") or "").strip()) for line in agenda
            if line["heading"].strip().upper() in sections]
    if not kept:
        return []
    lines = [f"## {heading}", ""]
    for number, (section, text) in enumerate(kept, start=1):
        link = f"[{section.title}](#{anchors[section.id]})"
        lines.append(f"{number}. {link}: {text}" if text else f"{number}. {link}")

    return [*lines, ""]


def _render_contents(sections: list[DraftSectionSpec],
                     anchors: dict[str, str],
                     heading: str) -> list[str]:
    """The table of contents as a list a reader clicks: each chapter, and under it each of its sections."""

    lines = [f"## {heading}", ""]
    for section in sections:
        lines.append(f"{'' if section.level <= 2 else '  '}- [{section.title}](#{anchors[section.id]})")

    return [*lines, ""]


def build_document(sections: list[DraftSectionSpec],
                   outline: dict,
                   cut_files: dict[str, list[str]],
                   headings: Any) -> str:
    """The document: the title, the summary, the agenda and the contents the answer and the headings give, then the
    draft's sections with each picture line replaced by its cut's figure. `headings` is the document language's set
    of fixed headings (`document_heading_utils.select_headings`)."""

    # STEP 1: the headings the draft prints, and the anchor each one gets
    _move_headings_down(sections)
    printed = [section for section in sections if section.level]
    by_id = {section.id: section for section in printed}
    summary = _render_summary(outline["summary"], headings.executive_summary)
    top = [outline["title"].strip()] + ([headings.executive_summary] if summary else [])
    # The agenda's and the contents' own headings come before the draft's, so their anchors are counted first
    has_agenda = any(line["heading"].strip().upper() in by_id for line in outline["agenda"])
    top += ([headings.agenda] if has_agenda else []) + ([headings.contents] if printed else [])
    found = document_text_utils.build_heading_anchors(top + [section.title for section in printed])
    anchors = {section.id: anchor for section, anchor in zip(printed, found[len(top):])}

    # STEP 2: the top of the document, then the draft with its pictures
    lines = [f"# {outline['title'].strip()}", "", *summary,
             *_render_agenda(outline["agenda"], by_id, anchors, headings.agenda),
             *(_render_contents(printed, anchors, headings.contents) if printed else [])]
    body = draft_structure_utils.replace_pictures(draft_structure_utils.render_sections(sections), cut_files)

    return "\n".join(lines) + "\n" + body


def _publish(ctx: RunContext,
             markdown: str,
             store: dict[str, Any]) -> Path:
    """`04_document.md` and the published folder from the document, as a quality run's: every placed figure's cut copied
    into the folder's `resources/`, and the provenance written. The published document's path."""

    text = document_text_utils.hide_secret_query_values(markdown)
    ctx.paths.summary.write_text(text, encoding="utf-8")
    cuts = store.get("cuts") or {}
    blocks, _ = document_block_utils.convert_placed_images(document_block_utils.split_into_blocks(text, {}), cuts)
    folder_store = illustration_action_service.build_empty_store(blocks)
    folder_store.update({"looks": store.get("looks") or {}, "cuts": cuts, "nextCut": int(store.get("nextCut") or 1),
                         **illustration_action_service.read_frame_records(store)})
    frames_file = phase_file_service.read_phase_file(ctx.paths, output_contract.PHASE_NUMBERS["frames_preparing"])

    return document_folder_service.write_document_folder(
        ctx.paths, folder_store, {"source": output_contract.DRAFT_FILE}, {},
        {item["slug"]: item["timestamp"] for item in frames_file.get("items", [])})


def _request_outline(ctx: RunContext,
                     recording: str,
                     store: dict[str, Any]) -> dict:
    """The conversation, then its answer kept on disk; the answer, or an empty one named for the recording when no
    answer came."""

    # STEP 1: the pictures, each in a conversation of its own; the panel's turns start again only on a fresh start
    model_name = config.settings.resolve_phase_model_name(PHASE)
    call_record_service.update_place(windowTokens=ctx.phase_windows.get(PHASE))
    if not build_pictures_path(ctx.paths).is_file():
        fast_turn_service.start_turns(ctx.paths.output_root, output_contract.FAST_DOCUMENT_SLUG)
    context = _build_context(ctx)
    settings = config.settings.video.direct_draft
    cutter = ("the program places each picture as its frame's screen area" if settings.is_picture_cut_by_program
              else f"{model_name} cuts the draft's pictures {settings.pictures_per_conversation} to a conversation")
    ctx.log.info(f"phase 4: a direct-draft run; {cutter}, then {model_name} submits the title, the summary and the "
                 f"agenda from the draft's outline, thinking {'on' if settings.is_thinking_on else 'off'}")
    _run_picture_conversations(ctx, recording, context, store, model_name)

    # STEP 2: the last call, with the submit tool alone, and its record on disk
    model = _bind_thinking(MODEL_FACTORY(model_name).bind_tools(build_tool_specs()))
    messages = build_messages(ctx.paths, recording)
    system_text, human_text = chain_response_utils.render_prompt_as_text(messages)
    illustration_action_service.clear_last_call(store)
    started = time.monotonic()
    submitted = _run_conversation(ctx, context, store, model, messages, (SUBMIT_TOOL,),
                                  config.settings.video.direct_draft.outline_calls, _ASK_FOR_SUBMIT)
    ctx.log.info(f"phase 4: the title, summary and agenda call ended in {time.monotonic() - started:.0f} s")
    if submitted is None:
        ctx.log.warning(f"phase 4: {_NOTHING_SUBMITTED.format(tool=SUBMIT_TOOL)}")
        submitted = {"title": recording, "summary": [], "agenda": [], "changes": []}

    # STEP 3: the answer kept before anything is built from it, and the call on disk as every call is
    json_store_utils.write_json(build_outline_path(ctx.paths), submitted)
    call_log_service.write_call_log(call_log_service.build_call_log_path(ctx.paths, output_contract.FAST_DOCUMENT_SLUG), {
        "phase": PHASE, "slug": output_contract.FAST_DOCUMENT_SLUG, "attempt": 1, "model": model_name,
        "request": {"system": system_text, "human": human_text}, "response": {"content": json.dumps(submitted)}})

    return submitted


def write_document(ctx: RunContext,
                   recording: str) -> Path:
    """The conversation, or the answer a resume finds kept, then the document built from it and published; the
    published document's path."""

    # STEP 1: an answer a killed run already got is kept: the conversation is the phase's whole cost
    store = {**illustration_action_service.build_empty_store([]), **document_file_service.read_image_store(ctx.paths)}
    outline_path = build_outline_path(ctx.paths)
    if outline_path.is_file():
        ctx.log.info(f"phase 4: the conversation ran before; building the document from {outline_path.name} again")
        outline = json_store_utils.read_json(outline_path)
    else:
        outline = _request_outline(ctx, recording, store)

    # STEP 2: the heading changes, each refused one named in the log, then the document
    draft = direct_draft_batch_service.build_draft_path(ctx.paths).read_text(encoding="utf-8")
    sections = draft_structure_utils.parse_sections(draft)
    for refusal in draft_structure_utils.apply_changes(sections, outline["changes"]):
        ctx.log.warning(f"phase 4: heading change skipped, {refusal}")
    headings = document_heading_utils.select_headings(ingesting_profile_service.read_document_language(ctx.paths.output_root))
    markdown = build_document(sections, outline, _list_cut_files(store), headings)

    # STEP 3: published
    document = _publish(ctx, markdown, store)
    ctx.log.info(f"phase 4: published as {document.parent.name}/{document.name}")

    return document
