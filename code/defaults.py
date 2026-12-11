"""Standing defaults for every course lesson.

These are the house rules of the pipeline, in one place. A lesson manifest may
narrow a value, but a lesson that omits it inherits it here — so a new course
cannot silently become a six-minute lesson with announcer narration.

    DURATION_SECONDS  8–10 minutes; short means missing teaching beats
    MUSIC_CUES        accents land on the chapter cuts of the generated bed
    TTS               local Qwen voice, spoken register, no announcer tone
    REVIEW_STATUSES   note lifecycle in the review workbench
"""
from __future__ import annotations

DURATION_SECONDS = [480, 600]

MUSIC_CUES = True

TTS = {
    "backend": "qwen3",
    "model": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
    "speaker": "dylan",
    "language": "Chinese",
    "device": "cuda:0",
    "instruct": "像面对面给一个学生讲课，语气自然、口语、有呼吸感，不要播音腔和朗诵腔；术语处放慢一点，句与句之间留自然停顿。",
}

REVIEW_STATUSES = ("todo", "fixed", "verified", "reopened")
