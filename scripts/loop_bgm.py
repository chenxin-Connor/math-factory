#!/usr/bin/env python3
"""Turn a MusicGen take into a seamless, pre-levelled loop.

MusicGen tends to decay after roughly 25 seconds, so this cuts the stable
opening section, crossfades its tail into its head, and lowers the result to
about -26 LUFS so it can sit under narration without further gain staging.

    .conda-env/bin/python scripts/loop_bgm.py \
        --src newvideo/lesson-01-v2/music/bgm-raw.wav \
        --out lessiondesign/lesson-01-bgm.wav
"""
import argparse
import wave

import numpy as np


def read_wav(path):
    with wave.open(str(path), "rb") as audio:
        rate = audio.getframerate()
        channels = audio.getnchannels()
        assert channels == 1, f"expected mono, got {channels} channels"
        samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
    return samples.astype(np.float64) / 32768, rate


def write_wav(path, samples, rate):
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        audio.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=str, required=True)
    parser.add_argument("--out", type=str, required=True)
    parser.add_argument("--start", type=float, default=0.5, help="seconds to skip at the head")
    parser.add_argument("--end", type=float, default=22.0, help="seconds to keep before the decay")
    parser.add_argument("--crossfade", type=float, default=2.0)
    parser.add_argument("--gain-db", type=float, default=-13.0)
    args = parser.parse_args()

    samples, rate = read_wav(args.src)
    segment = samples[int(args.start * rate):int(args.end * rate)].copy()
    fade = np.linspace(0, 1, int(args.crossfade * rate))
    head = segment[:len(fade)].copy()
    segment[-len(fade):] = segment[-len(fade):] * (1 - fade) + head * fade
    loop = segment[:-len(fade)] * (10 ** (args.gain_db / 20))
    peak = np.abs(loop).max()
    if peak > 0.5:
        loop *= 0.5 / peak

    write_wav(args.out, loop, rate)
    print(f"{args.out}: {len(loop) / rate:.1f}s loop, peak {np.abs(loop).max():.3f}, "
          f"loop-point jump {abs(loop[-1] - loop[0]):.4f}")


if __name__ == "__main__":
    main()
