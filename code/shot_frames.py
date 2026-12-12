"""Pull frames out of a built lesson and tile them for inspection.

A shot is judged at its opening and through its length, not on one frame:

    .conda-env/bin/python code/shot_frames.py lesson-02 p04-01 p06-01
    .conda-env/bin/python code/shot_frames.py lesson-02 p04-01 --offsets 0,30,60,120,240,480

Offsets are frames after the shot's first frame. Each shot becomes one strip in
/tmp/<lesson>-frames/, and the path of every strip is printed.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TILE = 480


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("lesson")
    parser.add_argument("shots", nargs="+")
    parser.add_argument("--offsets", default="0,15,30,60")
    args = parser.parse_args()
    folder = ROOT / "newvideo" / args.lesson
    video, timing = folder / "lesson.mp4", folder / "timeline.json"
    timeline = {shot["id"]: shot for shot in json.loads(timing.read_text(encoding="utf-8"))["shots"]}
    offsets = [int(value) for value in args.offsets.split(",")]
    out = Path(tempfile.gettempdir()) / f"{args.lesson}-frames"
    out.mkdir(exist_ok=True)
    last = min(offsets)
    for shot_id in args.shots:
        if shot_id not in timeline:
            raise SystemExit(f"{shot_id} is not in {timeline and 'timeline.json'}")
        start, frames = timeline[shot_id]["startFrame"], timeline[shot_id]["frames"]
        picks, inputs = [], []
        for index, offset in enumerate(offsets):
            frame = start + min(offset, frames - 1)
            path = out / f"{shot_id}-{offset}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                            f"select=eq(n\\,{frame})", "-frames:v", "1", str(path)], check=True)
            inputs += ["-i", str(path)]
            picks.append(f"[{index}:v]scale={TILE}:-1[v{index}]")
        strip = out / f"{shot_id}-{'-'.join(map(str, offsets))}.jpg"
        if len(offsets) == 1:   # one frame: the strip is the frame, at full width
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vf",
                            "scale=1280:-1", str(strip)], check=True)
        else:
            subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex",
                            ";".join(picks) + ";" + "".join(f"[v{i}]" for i in range(len(offsets)))
                            + f"hstack=inputs={len(offsets)}", str(strip)], check=True)
        print(strip)


if __name__ == "__main__":
    main()
