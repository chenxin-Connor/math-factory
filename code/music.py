"""Music bed helpers: the ambient loop, and cut-aware accents over any bed.

A generated bed loops over the whole lesson, so it cannot know where the picture
cuts. The fix is the same one a film composer uses: read the cut list, then place
a quiet accent on the cuts that start a new chapter. The bed stays generated, the
accents are code, and both land on real frames.
"""
import math
import sys
import wave
from array import array

SAMPLE_RATE = 24000
BEAT = 60 / 78
BARS = ((48, 55, 62, 64), (45, 52, 59, 60), (41, 48, 55, 57), (43, 50, 57, 62))


def compose_ambient(target):
    """Write a four-bar loop of soft sine pads and bell-like notes."""
    period = round(BEAT * 4 * len(BARS) * SAMPLE_RATE)
    samples = [0.0] * period

    def note(midi, beat, length, gain, bell=False):
        frequency = 440 * 2 ** ((midi - 69) / 12)
        start = round(beat * BEAT * SAMPLE_RATE)
        phase_step = 2 * math.pi * frequency / SAMPLE_RATE
        for index in range(round(length * SAMPLE_RATE)):
            time = index / SAMPLE_RATE
            if bell:
                envelope = min(time / 0.055, 1) * math.exp(-4.5 * time) * min((length-time) / 0.15, 1)
            else:
                envelope = min(time / 0.55, 1, (length-time) / 0.8)
            phase = phase_step * index
            tone = math.sin(phase) + (0.19 if bell else 0.07) * math.sin(phase * 2)
            samples[(start + index) % period] += gain * envelope * tone

    for index, (bass, fifth, ninth, third) in enumerate(BARS):
        for pitch, gain in ((bass, 0.068), (fifth, 0.048), (ninth, 0.025)):
            note(pitch, index * 4, BEAT * 4.55, gain)
        note(third + 12, index * 4 + 0.75, 1.5, 0.12, bell=True)
        note(ninth + 12, index * 4 + 2.65, 1.45, 0.078, bell=True)

    with wave.open(str(target), "wb") as audio:
        audio.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        audio.writeframes(array("h", (round(sample * 32767) for sample in samples)).tobytes())


def apply_cue_accents(source, target, cue_frames, fps=30, strength=1.0):
    """Mix chapter-start accents into an existing bed, aligned to real cuts.

    ``cue_frames`` are the frame numbers that open a new chapter. Each gets a low
    thump plus a soft bell, both quiet enough to sit under narration. Returns the
    number of accents written.
    """
    import wave
    from array import array

    with wave.open(str(source), "rb") as audio:
        channels = audio.getnchannels()
        rate = audio.getframerate()
        width = audio.getsampwidth()
        frames = audio.readframes(audio.getnframes())
    if width != 2:
        raise ValueError("cue accents expect a 16-bit bed")
    samples = array("h", frames)
    if sys.byteorder == "big":  # pragma: no cover - the pipeline runs on little-endian
        samples.byteswap()
    count = len(samples) // max(1, channels)

    def add(index, value):
        if 0 <= index < count:
            position = index * channels
            for channel in range(channels):
                samples[position + channel] = max(-32767, min(32767, samples[position + channel] + value))

    for order, frame in enumerate(cue_frames):
        start = round(frame / fps * rate)
        # Low thump: a short decaying sine that marks a cut without sounding like a drum.
        for index in range(round(0.42 * rate)):
            time = index / rate
            envelope = min(time / 0.012, 1) * math.exp(-9.0 * time)
            add(start + index, round(strength * (0.055 if order else 0.075) * envelope
                                    * math.sin(2 * math.pi * 62 * time) * 32767))
        # Bell: one quiet high partial so the accent reads on small speakers too.
        for index in range(round(1.1 * rate)):
            time = index / rate
            envelope = min(time / 0.01, 1) * math.exp(-3.2 * time)
            tone = math.sin(2 * math.pi * 1244 * time) * 0.6 + math.sin(2 * math.pi * 1866 * time) * 0.4
            add(start + index, round(strength * 0.022 * envelope * tone * 32767))
    if sys.byteorder == "big":  # pragma: no cover
        samples.byteswap()
    with wave.open(str(target), "wb") as audio:
        audio.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        audio.writeframes(samples.tobytes())
    return len(cue_frames)
