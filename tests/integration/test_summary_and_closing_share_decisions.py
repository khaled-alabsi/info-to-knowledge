"""Two made sections stating the same decision with different notes, and one decision with no text, through the real
summary request and the real closing-section list (DEFECTS 775). Made data: an invented AcmeSync move."""

from support import fixtures as fx
from support import harness

from graph.nodes import write_document_node
from models.attempt_request import AttemptRequest
from models.document_spec import DocumentChapterSpec, DocumentSpec, DocumentTopicSpec
from prompts import document_messages
from services import document_assembly_service
from services.ignore_list_service import IgnoreList


def test_the_summary_request_and_the_closing_section_hold_the_same_decision_defect():
    # The defect: the summary was asked to write from the second section's copy of a decision (its notes F9.4), while the
    # closing section listed the first (F2.1). The fix: both take the first copy, and neither an empty one.
    paths = fx.make_paths()
    first = {"paragraphs": [{"text": "The Gateway moves.", "entry_ids": ["F2.1"]}], "blocks": [],
             "decisions": [{"text": "The Gateway moves to AcmeSync.", "entry_ids": ["F2.1"]}, {"text": "", "entry_ids": ["F2.2"]}]}
    second = {"paragraphs": [{"text": "Jonas confirmed it.", "entry_ids": ["F9.4"]}], "blocks": [],
              "decisions": [{"text": "The Gateway moves to AcmeSync.", "entry_ids": ["F9.4"]}]}
    chapters = [DocumentChapterSpec(title="Plan", topics=[DocumentTopicSpec(title="Plan", sections=[first, second])])]
    inputs = write_document_node._build_summary_inputs("Q1 report", [], chapters, [], {})
    request = AttemptRequest(job_kind="summary", attempt=1, repository=paths.repository, module=paths.module, paths=paths,
                             ignore=IgnoreList(), inputs=inputs)
    document_messages.build_summary_messages(request)
    closing = document_assembly_service._list_claims(DocumentSpec(title="Q1 report", chapters=chapters), "decisions")
    harness.check("the summary and the closing section hold one decision, the same copy",
                  inputs["decisions"] == closing and [claim["entry_ids"] for claim in closing] == [["F2.1"]],
                  f"summary {inputs['decisions']} closing {closing}")
