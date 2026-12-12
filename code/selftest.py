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

from defaults import DURATION_TOLERANCE, MUSIC_CUES, TTS  # noqa: E402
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
    low, high = DURATION_TOLERANCE
    check("defaults.duration_matches_source", low <= 1.0 <= high, str(DURATION_TOLERANCE))
    check("defaults.music_cues", MUSIC_CUES is True)
    check("defaults.tts_is_local", TTS["backend"] == "qwen3", TTS["model"])
    check("defaults.tts_spoken_register", "口语" in TTS["instruct"] and "播音腔" in TTS["instruct"])
    check("prepare_preview.takes_music_cues", "music_cues" in prepare_preview.__code__.co_varnames)

    # The scrolling board must write and scroll every row inside its own shot; a row
    # that is still being written at the cut jumps to its finished state.
    sys.path.insert(0, str(ROOT / "code" / "manim"))
    from scroll_board import FIRST_LINE, HOLD, SCROLL, WRITE, row_plan
    for speech, fresh in [(18, 1), (30, 2), (25, 2), (30, 6), (12, 6), (8, 4), (5, 6)]:
        plan = row_plan(speech, fresh)
        moves = WRITE + HOLD + SCROLL
        last_end = plan[-1][0] + moves * plan[-1][1]
        ordered = all(b[0] >= a[0] for a, b in zip(plan, plan[1:]))
        check(f"scroll_board.row_plan_finishes_in_shot({speech}s,{fresh}rows)",
              len(plan) == fresh and ordered and last_end <= speech + 1e-9,
              f"last row's moves end at {last_end:.2f}s")
    check("scroll_board.first_row_starts_at_once", row_plan(18, 1)[0][0] == FIRST_LINE)
    check("scroll_board.no_rows_no_plan", row_plan(18, 0) == [])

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

    # The board plan is mandatory and must cover every shot.
    from board_plan import check_boards
    from continuity import continuity_check
    base = json.loads((ROOT / "code/fixtures/lesson.json").read_text(encoding="utf-8"))
    try:
        stripped = dict(base)
        stripped.pop("boards")
        validate(stripped)
        check("boards.required", False, "spec without boards passed validate()")
    except ValueError:
        check("boards.required", True)
    gaps = check_boards({**base, "boards": base["boards"][:1]})
    check("boards.coverage", any("without a board" in problem for problem in gaps), str(gaps)[:120])
    flipped = {"shots": [
        {"id": f"s{i}", "headline": f"第 {i} 条", "manim_full_frame": True,
         "course_board": {"chapter": "三条性质", "part": 1, "total": 1, "items": [f"第 {i} 条"]}}
        for i in range(3)]}
    risk = continuity_check(flipped)
    check("continuity.flags_page_flipping", len(risk["flip_risk"]) == 1, risk["advice"][:80])
    carried = {"shots": [
        {"id": f"s{i}", "headline": f"第 {i} 条", "manim_full_frame": True,
         "course_board": {"chapter": "三条性质", "part": 1, "total": 1, "items": [f"第 {i} 条"]},
         "visual": {"carry": [f"第 {j} 条" for j in range(i)]}}
        for i in range(3)]}
    check("continuity.accepts_carried_board", not continuity_check(carried)["flip_risk"])
    template = json.loads((ROOT / "code/templates/lesson.json").read_text(encoding="utf-8"))
    check("boards.in_template", not check_boards({**template, "shots": [
        {"id": shot["id"], "headline": shot["headline"]} for shot in template["shots"]]}))

    # Source coverage: the lesson must walk the transcript, not skip stretches.
    from source_coverage import source_coverage_check
    knowledge = {"chapters": [{"label": "证明", "start": 0.0, "end": 400.0, "transcript": [1]}]}
    sparse = {"fidelity": "full", "shots": [
        {"id": "s1", "headline": "证明", "course_board": {"chapter": "证明"}, "source": ["00:10"]}]}
    gap = source_coverage_check(sparse, knowledge)
    check("source_coverage.flags_gap", bool(gap["problems"]), str(gap["problems"])[:100])
    dense = {"fidelity": "full", "shots": [
        {"id": "s1", "headline": "证明", "course_board": {"chapter": "证明"}, "source": ["00:00"]},
        {"id": "s2", "headline": "证明", "course_board": {"chapter": "证明"}, "source": ["01:30"]},
        {"id": "s3", "headline": "证明", "course_board": {"chapter": "证明"}, "source": ["03:00", "04:30"]},
        {"id": "s4", "headline": "证明", "course_board": {"chapter": "证明"}, "source": ["06:00", "06:30"]}]}
    check("source_coverage.accepts_dense_citations", not source_coverage_check(dense, knowledge)["problems"])

    # Every registered term shows its English original in the subtitles.
    import copy
    from term_qc import terminology_check
    lesson02 = json.loads((ROOT / "lessiondesign/lesson-02.json").read_text(encoding="utf-8"))
    check("terms.english_in_captions", not terminology_check(lesson02)["problems"])
    stripped = copy.deepcopy(lesson02)
    for shot in stripped["shots"]:
        shot["caption"] = "去掉所有英文后的字幕"
    problems = terminology_check(stripped)["problems"]
    check("terms.english_gate_detects_loss",
          any(item["rule"] == "english_caption" for item in problems))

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
