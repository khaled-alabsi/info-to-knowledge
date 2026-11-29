"""An invented transcript with no punctuation, whose third segment opened with three words Whisper barely heard: phase
1's `transcription_service.drop_unheard_words` removes them and keeps the segment's start, so the segment's first kept
word starts after it. The frames' speech windows are then cut by `transcript_slice_utils.build_frame_slices`, which
looked for the pause by comparing each word's start with the segments' starts exactly: no pause matched, and the
frame's speech stopped mid-sentence (DEFECTS 751)."""

from support import harness

from services import transcription_service
from utils import transcript_slice_utils


def _build_segment(start: float,
                   end: float,
                   text: str,
                   unheard_lead: int = 0) -> dict:
    """A segment as the transcription writes it, its words spread evenly, the first `unheard_lead` barely heard."""

    tokens = text.split()
    step = (end - start) / len(tokens)
    words = [{"word": f" {token}", "start": start + index * step, "end": start + (index + 1) * step,
              "probability": 0.001 if index < unheard_lead else 0.9}
             for index, token in enumerate(tokens)]

    return {"text": f" {text}", "start": start, "end": end, "words": words}


def test_a_frame_s_speech_ends_at_the_pause_before_a_segment_whose_first_words_were_dropped_defect():
    # The pause before the third segment was missed once its unheard first words were dropped
    # Now a pause is where a segment's first kept word starts
    segments = [_build_segment(0.0, 6.0, "Jonas opens the Gateway console and then tries to install"),
                _build_segment(6.0, 9.0, "a new AcmeSync package"),
                _build_segment(9.0, 14.0, "uh um er which fills the whole disk", unheard_lead=3)]
    heard = [transcription_service.drop_unheard_words(segment) for segment in segments]
    harness.check("the third segment lost its three unheard words and kept its start",
                  heard[2]["text"] == " which fills the whole disk" and heard[2]["start"] == 9.0
                  and heard[2]["words"][0]["start"] > 9.0, str(heard[2]))
    slices = transcript_slice_utils.build_frame_slices(heard, [0.0, 7.0], 14.0, None)
    harness.check("the first frame keeps its words up to the pause", slices[0]["current"].endswith("AcmeSync package"),
                  repr(slices[0]["current"]))
    harness.check("the next frame starts after the pause", slices[1]["current"] == "which fills the whole disk",
                  repr(slices[1]["current"]))
