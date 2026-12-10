"""Check the exported audio and movement against a lesson's cue timeline."""
import wave

import numpy as np

AUDIO_RATE = 16000
MOTION_RATE = 6
FRAME_SIZE = (64, 112)


def envelope(samples, rate):
    width = rate // 50  # 20 ms blocks
    blocks = len(samples) // width
    return np.sqrt(np.mean(samples[:blocks * width].astype(float).reshape(blocks, width) ** 2, axis=1))


def narration_check(run, video, timing, assets):
    decoded = run("ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", AUDIO_RATE,
                  "-f", "s16le", "-", capture_output=True).stdout
    samples = np.frombuffer(decoded, dtype="<i2")
    fps = timing["fps"]
    checks = []
    for shot in timing["shots"]:
        for cue in shot["voiceCues"]:
            start = (shot["startFrame"] + cue["from"]) * AUDIO_RATE // fps
            with wave.open(str(assets / cue["audio"]), "rb") as audio:
                source = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
                rate = audio.getframerate()
            reference = envelope(source, rate)
            if len(reference) < 8 or reference.std() < 15:
                raise ValueError(f"{shot['id']}: the scheduled narration asset is too quiet or too short.")
            correlations = []
            for shift in (0, -1, 1, -2, 2):
                first = start + shift * (AUDIO_RATE // 50)
                if first < 0:
                    continue
                end = first + len(reference) * (AUDIO_RATE // 50)
                export = envelope(samples[first:end], AUDIO_RATE)
                if len(export) == len(reference) and export.std() >= 12:
                    correlations.append(float(np.corrcoef(reference, export)[0, 1]))
            score = max(correlations, default=0.0)
            if score < 0.50:
                raise ValueError(f"{shot['id']} @ {start / AUDIO_RATE:.2f}s: the exported audio does not match the narration asset.")
            checks.append(score)
    return {"cues_checked": len(checks), "lowest_envelope_correlation": round(min(checks), 3),
            "method": "20 ms audio envelope comparison with a ±40 ms search window"}


def motion_check(run, video, timing):
    shots = [shot for shot in timing["shots"] if shot.get("manim_full_frame")]
    if not shots:
        return {"full_frame_manim_shots": 0, "motion_detected": 0, "review": []}
    width, height = timing["width"], timing["height"]
    crop = f"crop={int(width * 0.9) // 2 * 2}:{int(height * 0.57) // 2 * 2}:{int(width * 0.05)}:{int(height * 0.21)}"
    rows, columns = FRAME_SIZE
    decoded = run("ffmpeg", "-v", "error", "-i", video, "-an", "-vf",
                  f"fps={MOTION_RATE},{crop},scale={columns}:{rows}:flags=area,format=gray",
                  "-f", "rawvideo", "-", capture_output=True).stdout
    frames = np.frombuffer(decoded, dtype=np.uint8).reshape(-1, rows, columns)
    fps = timing["fps"]
    review = []
    for shot in shots:
        # Exclude frame pairs that could cross a cut or include the subtitle strip.
        start = (shot["startFrame"] * MOTION_RATE + fps - 1) // fps + 1
        end = (shot["startFrame"] + shot["frames"]) * MOTION_RATE // fps
        region = frames[start:end].astype(np.int16)
        changes = np.count_nonzero(np.abs(np.diff(region, axis=0)) >= 10, axis=(1, 2))
        if int(changes.max(initial=0)) < 8:
            review.append(shot["id"])
    return {"full_frame_manim_shots": len(shots), "motion_detected": len(shots) - len(review), "review": review}
