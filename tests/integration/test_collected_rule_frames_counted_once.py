"""Two made critique rules of one anti-pattern, both naming frame 5 of one batch, through the real grouping, the real
merge of a phase 6 answer and the real rule-set file (DEFECTS 780). Made data: an invented AcmeSync run's critiques."""

from support import fixtures as fx
from support import harness

from services import critique_collection_service

RULES = [{"name": "A Gateway form is quoted without its field names", "what_it_is": "the outline names the form only.",
          "how_to_avoid": "quote each field's label.", "frames": [5], "batch": "frames-004-005"},
         {"name": "A Gateway form is quoted without its field names.", "what_it_is": "the field labels are left out.",
          "how_to_avoid": "quote every label on the form.", "frames": [5], "batch": "frames-004-005"}]


def test_a_rule_seen_on_one_frame_says_one_frame_defect():
    # The defect: the rule set said "Seen in: 1 batch, 2 frames" for an anti-pattern two rules named on frame 5 alone.
    # The fix: a group counts each frame it was seen on once.
    paths = fx.make_paths()
    groups = critique_collection_service.group_rules(RULES)
    merged, worded = critique_collection_service.merge_worded_groups(
        groups, [{"name": "Group 1: A form is quoted without its field names", "what_it_is": "the outline names the form.",
                  "how_to_avoid": "quote each field's label."}])
    path = critique_collection_service.write_rule_set(paths, merged, worded)
    text = path.read_text(encoding="utf-8")
    harness.check("the rule says one frame", "Seen in: 1 batch, 1 frame" in text, text)
