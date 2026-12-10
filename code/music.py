"""Generate the original ambient bed used in the set theory lesson."""
import math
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
