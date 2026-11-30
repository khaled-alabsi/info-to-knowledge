"""A chapter section with two paragraphs of the same words, one leading into a code block and one into nothing, read by
the real section reader every written section passes (DEFECTS 769). Made data: an invented AcmeSync go-live section,
invented names."""

from support import harness

from utils import section_markdown_utils

_SECTION = ("Jonas starts the go-live [F12.1].\n\nThe command is:\n\n```\nacmesync tenant go-live partner-b\n```\n\n"
            "Jonas reruns it after the Gateway restart [F13.1].\n\n"
            "The command is:\n\nThe rollback waits for Friday [F14.2].")


def test_a_lead_in_into_nothing_is_ended_where_it_stands_when_an_earlier_one_has_its_words_defect():
    # The defect: the full stop landed on the first paragraph with the same words, the one before the code block. The
    # fix: the paragraph that leads into nothing is the one ended.
    record = section_markdown_utils.build_section_record(_SECTION)
    texts = [paragraph["text"] for paragraph in record["paragraphs"]]
    lead_ins = [text for text in texts if text.startswith("The command is")]
    harness.check("the lead-in before the code block keeps its colon, the one into nothing ends in a full stop",
                  lead_ins == ["The command is:", "The command is."], str(texts))
