"""Render Remotion plates once per cue, then composite the full-rate Manim clips."""
import json
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RATE = 48_000


def encode_lesson(timing, assets, stage, browser, concurrency):
    fps = timing["fps"]
    if fps <= 0 or RATE % fps:
        raise ValueError("This export needs a frame rate that divides the PCM sample rate.")
    # A shot is drawn inside a course board unless its own picture covers the
    # whole frame (the title cards); such a shot has no board to render.
    if any(not shot.get("course_board") and not (shot.get("manim_full_frame") and shot.get("video"))
           for shot in timing["shots"]):
        raise ValueError("Plate export requires a course board on every shot.")

    def run(*args, **kwargs):
        subprocess.run([str(part) for part in args], check=True, **kwargs)

    jobs = []
    bytes_per_frame = RATE // fps * 2
    with wave.open(str(stage / "narration.wav"), "wb") as recording:
        recording.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for shot in timing["shots"]:
            local = 0
            for cue in shot["voiceCues"]:
                with wave.open(str(assets / cue["audio"]), "rb") as audio:
                    pcm = audio.readframes(audio.getnframes())
                count = cue["frames"]
                recording.writeframes(pcm.ljust(count * bytes_per_frame, b"\0"))
                # Sample the final state of this cue. Manim itself retains all its frames.
                jobs.append({"sample": shot["startFrame"] + local + count - 1, "local": local,
                             "frames": count, "video": shot.get("video"), "full": shot.get("manim_full_frame")})
                local += count
            hold = shot["frames"] - local
            if hold:
                recording.writeframes(bytes(hold * bytes_per_frame))
                jobs.append({"sample": shot["startFrame"] + local, "local": local,
                             "frames": hold, "video": shot.get("video"), "full": shot.get("manim_full_frame")})
    for index, job in enumerate(jobs):
        job["index"] = index
    job_file = stage / "plates.json"
    job_file.write_text(json.dumps(jobs), encoding="utf-8")
    render = Path(__file__).resolve().parent / "remotion"
    args = [browser] if browser else []
    run("node", "render-plates.mjs", stage / "timeline.json", job_file, stage, *args, cwd=render)

    def render_segment(job):
        index, count = job["index"], job["frames"]
        command = ["ffmpeg", "-v", "error", "-filter_complex_threads", "1",
                   "-loop", "1", "-framerate", fps, "-i", stage / f"plate-{index}.png"]
        if job["video"]:
            overlay = ("[1:v][0:v]overlay=0:0:eof_action=repeat" if job["full"] else
                       "[1:v]scale=692:390[diagram];[0:v][diagram]overlay=476:144:eof_action=repeat")
            command += ["-ss", job["local"] / fps, "-i", assets / job["video"],
                        "-filter_complex", overlay]
        command += ["-frames:v", count, "-an", "-c:v", "libx264", "-threads", "2",
                    "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
                    stage / f"segment-{index}.mp4"]
        run(*command)

    with ThreadPoolExecutor(max_workers=min(concurrency, 6)) as pool:
        list(pool.map(render_segment, jobs))
    (stage / "concat.txt").write_text(
        "".join(f"file 'segment-{index}.mp4'\n" for index in range(len(jobs))), encoding="utf-8"
    )
    command = ["ffmpeg", "-v", "error", "-f", "concat", "-safe", "0", "-i", stage / "concat.txt",
               "-i", stage / "narration.wav"]
    if timing.get("music"):
        duration = timing["frames"] / fps
        command += [
            "-stream_loop", "-1", "-i", assets / timing["music"],
            "-filter_complex", f"[2:a]volume=0.16,afade=d=1,afade=t=out:st={duration - 3}:d=3[bed];"
                               "[1:a][bed]amix=inputs=2:duration=first:normalize=0[mix]",
            "-map", "0:v", "-map", "[mix]",
        ]
    else:
        command += ["-map", "0:v", "-map", "1:a"]
    run(*command, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        stage / "lesson.mp4")
