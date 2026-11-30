"""A made phase 6 answer that keeps none of the run's two anti-pattern groups, written by the real dispatch writer and
judged by the real rule-set check (DEFECTS 779). Made data: two invented critique rules of an AcmeSync run."""

from support import fixtures as fx
from support import harness

from models.attempt_request import AttemptRequest
from services import chain_dispatch_service
from services import critique_collection_service
from services.ignore_list_service import IgnoreList
from validators import item_validator

RULES = [{"name": "A table is outlined without its row labels", "what_it_is": "the outline stops at the columns.",
          "how_to_avoid": "quote every row's label.", "frames": [1], "batch": "frames-000-001"},
         {"name": "A Gateway form is quoted without its field names", "what_it_is": "the outline names the form only.",
          "how_to_avoid": "quote each field's label.", "frames": [4], "batch": "frames-004-005"}]


def test_phase_6_keeping_no_group_is_accepted_defect():
    # The defect: an answer dropping every group, which the instruction allows, was written as a file the check
    # refused as unreadable, blocking phase 6. The fix: the file then says "Nothing to criticise".
    paths = fx.make_paths()
    groups = critique_collection_service.group_rules(RULES)
    request = AttemptRequest(job_kind="critique-collection", attempt=1, repository=paths.repository, module=paths.module,
                             paths=paths, ignore=IgnoreList(), inputs={"groups": groups})
    for parsed in ({"rules": [], "is_nothing_to_criticise": True}, {"rules": [{"name": "Some other rule"}]}):
        chain_dispatch_service._write_critique_collection(request, parsed)
        codes = harness.codes(item_validator.validate_critique_collection_record(paths, [group["name"] for group in groups]))
        harness.check(f"keeping no group ({parsed}) is accepted", not codes, str(codes))
