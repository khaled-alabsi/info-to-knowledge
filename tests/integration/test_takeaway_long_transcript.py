"""A takeaway of a recording with more than 9,999 spoken lines, checked by the real takeaway check against the ids the
program numbers the transcript with (DEFECTS 760). Made data: an invented transcript of 10,001 short spoken lines and a
takeaway file citing its last ones."""

import tempfile
from pathlib import Path

from support import fixtures as fx
from support import harness

from services import takeaway_document_service
from utils import speech_markdown_utils
from validators import takeaway_validator

_TAKEAWAY = """# The Gateway weekly

## Agreed
- Jonas ships the AcmeSync badge on Friday. [S9999, S10000]

## Not settled
- It is not known who reviews the badge. [S10001]
"""


def test_a_takeaway_citing_lines_past_s9999_passes_the_check_defect():
    # The defect: the program numbers the 10,000th spoken line S10000, the takeaway reader took four digits only, so
    # every line citing it read as uncited and the check refused the takeaway. The fix: the reader takes any length.
    paths = fx.make_paths(Path(tempfile.mkdtemp()))
    transcript = {"segments": [{"text": f"line {number}", "start": number * 1.0, "end": number * 1.0 + 0.5}
                               for number in range(1, 10002)]}
    known_ids = [line["id"] for line in speech_markdown_utils.list_numbered_lines(transcript)]
    path = takeaway_document_service.build_takeaway_path(paths)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_TAKEAWAY, encoding="utf-8")
    codes = harness.codes(takeaway_validator.validate_takeaway_record(paths, known_ids))
    harness.check("the transcript's last lines are numbered past S9999", known_ids[-2:] == ["S10000", "S10001"],
                  str(known_ids[-2:]))
    harness.check("and the takeaway citing them passes the check", codes == set(), str(codes))
