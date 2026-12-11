#!/usr/bin/env python3
"""Generate a calm, loopable background bed with local MusicGen.

Run inside the musicgen Conda environment, which has its own torch 2.1 build:

    /home/ethan/miniconda3/envs/musicgen/bin/python scripts/generate_bgm.py \
        --out newvideo/lesson-01-v2/music/bgm-raw.wav

MusicGen decays on long generations, so this writes a single stable opening
section and leaves the looping to loop_bgm.py.
"""
import argparse
import json
import sys
import time
from pathlib import Path

MUSICGEN_ROOT = Path("/data/ethan/agent/musicGen")
DEFAULT_PROMPT = (
    "gentle calm ambient background music, soft warm piano notes and light airy pads, "
    "minimal electronic texture, slow tempo, thoughtful and focused mood for a math lesson, "
    "no drums, no vocals, no melody hook, unobtrusive, loopable"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--duration", type=float, default=70.0)
    parser.add_argument("--model", default="facebook/musicgen-small")
    args = parser.parse_args()

    sys.path.insert(0, str(MUSICGEN_ROOT))
    import torch
    from audiocraft.models import MusicGen
    from audiocraft.data.audio import audio_write

    started = time.time()
    model = MusicGen.get_pretrained(args.model, device="cuda")
    print(f"model loaded in {time.time() - started:.1f}s", flush=True)
    model.set_generation_params(duration=args.duration)
    with torch.inference_mode():
        wav = model.generate([args.prompt], progress=False)
    torch.cuda.synchronize()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    audio_write(str(args.out), wav[0].detach().cpu().float(), model.sample_rate,
                strategy="loudness", loudness_compressor=True)
    metrics = {
        "model": args.model, "prompt": args.prompt,
        "requested_duration_seconds": args.duration,
        "generation_seconds": round(time.time() - started, 1),
        "sample_rate": model.sample_rate,
        "output": str(args.out),
    }
    args.out.with_suffix(".metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2), flush=True)


if __name__ == "__main__":
    main()
