"""Phase 1 reads a recording's sound through faster-whisper's own audio reader (PyAV), with the libraries
`requirements.txt` installs: a fresh install, such as the container image, must open a sound file there."""

from __future__ import annotations

import math
import struct
import tempfile
import wave
from pathlib import Path

from faster_whisper.audio import decode_audio

from support import harness

SAMPLE_RATE = 16000
SECONDS = 2


def _write_tone(path: Path) -> None:
    """A two-second 440 Hz tone, mono, 16-bit, the shape phase 1 hands the speech model."""

    with wave.open(str(path), "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(SAMPLE_RATE)
        samples = (int(12000 * math.sin(2 * math.pi * 440 * index / SAMPLE_RATE))
                   for index in range(SAMPLE_RATE * SECONDS))
        sound.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))


def test_the_speech_model_reads_a_recordings_sound_defect():
    # Defect: in the container phase 1 failed with "open() got an unexpected keyword argument 'metadata_errors'":
    # PyAV 19 dropped the argument faster-whisper's reader passes. Fix: requirements.txt pins av==18.1.0.
    path = Path(tempfile.mkdtemp()) / "tone.wav"
    _write_tone(path)
    audio = decode_audio(str(path), sampling_rate=SAMPLE_RATE)
    harness.check("the sound is read whole, two seconds of samples", len(audio), SAMPLE_RATE * SECONDS)
