"""A Fast run's phase 4, its picture conversation stopped unfinished and then resumed, through the real phase 4 node,
the real frame tools and the real pictures file (DEFECTS 761). Made data: a run folder of 10 rendered white frames, an
invented two-picture draft, and a scripted model."""

from langchain_core.messages import AIMessage

from support import harness
from cases import test_direct_draft as fast

import config


class _StopsAtTheOutline(fast._ScriptedModel):
    """The picture replies of its script, then the model host gone at the outline call."""

    def invoke(self, messages: list) -> AIMessage:
        if len(self.calls) >= len(self.replies):
            raise RuntimeError("the model host went away")

        return super().invoke(messages)


def test_a_resumed_fast_run_asks_the_unfinished_picture_group_again_defect():
    # The defect: a picture group whose conversation never called `finish_picture` was stored finished, so the run
    # stopped at the outline call resumed straight to the outline. The fix: the resume asks that group again.
    ctx = fast._make_run(10)
    fast.direct_draft_batch_service.build_draft_path(ctx.paths).write_text(
        "# Draft of Gateway-demo.mp4\n\n## Gateway\n\nJonas signs every AcmeSync token.\n\n{{frame-001: Step 1}}\n\n"
        "{{frame-002: Step 2}}\n\n", encoding="utf-8")
    settings = config.settings.video.direct_draft
    previous_size, previous_calls = settings.pictures_per_conversation, settings.picture_calls
    settings.pictures_per_conversation, settings.picture_calls = 2, 2
    submit = {"title": "Gateway", "summary": ["Jonas signs every AcmeSync token."], "agenda": [], "changes": []}
    unfinished = _StopsAtTheOutline([AIMessage(content="Looking."), AIMessage(content="Still looking.")])
    resumed = fast._ScriptedModel([fast._call("finish_picture", {}, 1), fast._call("submit_outline", submit, 2)])
    try:
        try:
            fast._run_phase_4(ctx, unfinished)
        except RuntimeError:
            pass
        fast._run_phase_4(ctx, resumed)
    finally:
        settings.pictures_per_conversation, settings.picture_calls = previous_size, previous_calls
    images = [fast._count_images(call[1]) for call in resumed.calls]
    harness.check("the resume shows the two pictures' frames again before the outline", images[:1] == [2], str(images))
