"""Fast regression check for the pipeline itself — no rendering.

    python code/selftest.py

Guards the parts that break silently: standing defaults, spec validation, the
terminology and layout gates against every lesson that has a built timeline,
the review gate's state machine, and the scaffold. Run it after changing the
pipeline, the templates or any gate; it finishes in seconds.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from defaults import DURATION_SECONDS, MUSIC_CUES, TTS  # noqa: E402
from pipeline import prepare_preview, validate  # noqa: E402
from review_gate import review_status  # noqa: E402

results = []


def check(name, condition, detail=""):
    results.append({"check": name, "ok": bool(condition), "detail": detail})


def specs():
    found = [(path, json.loads(path.read_text(encoding="utf-8")))
             for path in sorted((ROOT / "lessiondesign").glob("*.json"))
             if not path.name.endswith(".pipeline.json")]
    found.append((ROOT / "code/fixtures/lesson.json",
                  json.loads((ROOT / "code/fixtures/lesson.json").read_text(encoding="utf-8"))))
    return found


def main():
    check("defaults.duration", DURATION_SECONDS == [480, 600], str(DURATION_SECONDS))
    check("defaults.music_cues", MUSIC_CUES is True)
    check("defaults.tts_is_local", TTS["backend"] == "qwen3", TTS["model"])
    check("defaults.tts_spoken_register", "口语" in TTS["instruct"] and "播音腔" in TTS["instruct"])
    check("prepare_preview.takes_music_cues", "music_cues" in prepare_preview.__code__.co_varnames)

    for path, lesson in specs():
        try:
            validate(lesson)
            check(f"validate.{path.name}", True)
        except (ValueError, KeyError, TypeError) as error:
            check(f"validate.{path.name}", False, str(error))

    from layout_qc import layout_check
    from term_qc import terminology_check
    for manifest_path in sorted((ROOT / "lessiondesign").glob("*.pipeline.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        spec = (manifest_path.parent / manifest["spec"]).resolve()
        output = (manifest_path.parent / manifest["output"]).resolve()
        timeline_path = output / "timeline.json"
        if not spec.is_file() or not timeline_path.is_file():
            continue
        lesson = json.loads(spec.read_text(encoding="utf-8"))
        timing = json.loads(timeline_path.read_text(encoding="utf-8"))
        try:
            terminology = terminology_check(spec)
            check(f"terminology.{manifest_path.stem}", not terminology["problems"],
                  "; ".join(f"{p['rule']} {p['where']}" for p in terminology["problems"])[:200])
        except Exception as error:  # a crashing gate is a failing gate
            check(f"terminology.{manifest_path.stem}", False, f"{type(error).__name__}: {error}")
        try:
            layout = layout_check(spec, timing)
            check(f"layout.{manifest_path.stem}", not layout["problems"],
                  "; ".join(f"{p['shot']} {p['kind']}" for p in layout["problems"])[:200])
        except Exception as error:
            check(f"layout.{manifest_path.stem}", False, f"{type(error).__name__}: {error}")

    # Review gate state machine, on a throwaway copy so the real notes stay intact.
    source = ROOT / "newvideo/lesson-02"
    if source.is_dir():
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "lesson"
            folder.mkdir()
            shutil.copyfile(source / "timeline.json", folder / "timeline.json")
            shutil.copyfile(source / "lesson.mp4", folder / "lesson.mp4")
            unsigned = review_status(folder)
            check("review.unsigned_blocks", not unsigned["ok"] and unsigned["problems"], str(unsigned["problems"])[:120])
            (folder / "review.json").write_text(json.dumps({
                "notes": [{"id": "n1", "status": "todo"}],
                "signoff": {"at": "t", "video": review_status(folder)["signoff"]},
            }), encoding="utf-8")
            with_open = review_status(folder)
            check("review.open_note_blocks", not with_open["ok"] and "note(s)" in with_open["problems"][0])
            data = json.loads((folder / "review.json").read_text(encoding="utf-8"))
            data["notes"][0]["status"] = "verified"
            data["signoff"]["video"] = review_status(folder)["current_video"] and {
                "mtime": 1, "size": 2}
            (folder / "review.json").write_text(json.dumps(data), encoding="utf-8")
            stale = review_status(folder)
            check("review.stale_signoff_blocks", not stale["ok"] and any("earlier render" in p for p in stale["problems"]))
            from review_gate import video_fingerprint
            data["signoff"]["video"] = video_fingerprint(folder / "lesson.mp4")
            (folder / "review.json").write_text(json.dumps(data), encoding="utf-8")
            check("review.signed_passes", review_status(folder)["ok"])

    # Scaffold produces a valid, compiling lesson.
    from scaffold import create
    with tempfile.TemporaryDirectory() as tmp:
        try:
            spec, targets = create("lesson-selftest", "自测课", tmp, url="https://www.youtube.com/watch?v=x")
            validate(spec)
            check("scaffold.valid_spec", True)
            check("scaffold.scene_compiles", targets["lesson-selftest-scenes.py"].is_file())
        except Exception as error:
            check("scaffold.valid_spec", False, f"{type(error).__name__}: {error}")

    width = max(len(item["check"]) for item in results)
    failures = [item for item in results if not item["ok"]]
    for item in results:
        mark = "PASS" if item["ok"] else "FAIL"
        print(f"{mark}  {item['check'].ljust(width)}  {item['detail']}")
    print(f"\n{len(results) - len(failures)}/{len(results)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
