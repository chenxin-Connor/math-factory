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
from pipeline import check_duration, prepare_preview, scene_source_problems, validate  # noqa: E402
from review_gate import review_status  # noqa: E402

results = []


def check(name, condition, detail=""):
    results.append({"check": name, "ok": bool(condition), "detail": detail})


def _raises(call):
    try:
        call()
        return False
    except ValueError:
        return True


def _duration_ok(timing, bounds):
    try:
        check_duration(timing, bounds)
        return True
    except ValueError:
        return False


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
    from tokens import HEADER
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

    # A page that opens with neither a carried line nor a picture writes its
    # first row at once: the viewer is never left on an empty board.
    empty = row_plan(12.8, 1, empty=True)
    check("scroll_board.empty_page_writes_at_once", empty[0][0] <= 0.3, str(empty))
    for speech, fresh in [(20, 4), (9, 1), (40, 8)]:
        plan = row_plan(speech, fresh, empty=True)
        last_end = plan[-1][0] + (WRITE + HOLD + SCROLL) * plan[-1][1]
        check(f"scroll_board.empty_page_plan({speech}s,{fresh}rows)",
              len(plan) == fresh and last_end <= speech + 1e-9 and all(
                  b[0] >= a[0] for a, b in zip(plan, plan[1:])), f"last row ends at {last_end:.2f}s")

    # Manim holds a still frame without running updater functions, and a shot
    # opens on such a hold. A picture pinned to the camera must therefore be in
    # place before any updater has run, or it sits at the frame's bottom edge
    # for the first second of the shot.
    import json
    import layout_qc
    from scroll_board import FIGURE
    scene_module = layout_qc._load_scene_module(ROOT / "lessiondesign" / "lesson-02-scenes.py")

    class Opening(scene_module.ScrollBoard):
        gap = None

        def _figure(self, name):
            group = super()._figure(name)
            wanted = self.camera.frame.get_y() + (FIGURE["top"] + FIGURE["bottom"]) / 2
            type(self).gap = abs(group.get_center()[1] - wanted)
            return group

    shot = {"id": "opening-test", "headline": "非负", "frames": 90,
            "course_board": {"chapter": "Dirac 序列", "part": 4, "total": 7},
            "progress": {"segments": [0.2] * 7, "index": 3},
            "visual": {"carry_rows": [], "rows": ["\\delta_k \\ge 0"], "scroll_start": 0,
                       "figure": "dirac-properties"},
            "cue_timing": [{"from": 0, "frames": 80}]}
    import os
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        shot_path = Path(tmp) / "shot.json"
        shot_path.write_text(json.dumps(shot), encoding="utf-8")
        os.environ["LESSON_SHOT"] = str(shot_path)
        try:
            layout_qc._final_state(Opening())
            check("scroll_board.figure_pinned_before_first_frame",
                  Opening.gap is not None and Opening.gap < 1e-6, str(Opening.gap))
        except Exception as error:  # noqa: BLE001 - reported as a failed check
            check("scroll_board.figure_pinned_before_first_frame", False, str(error)[:120])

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

    # The history opening: every lesson states where its question came from,
    # on cited evidence, and its length is not held against the source.
    import copy
    from history_qc import history_check
    from pipeline import check_duration
    lesson02 = json.loads((ROOT / "lessiondesign/lesson-02.json").read_text(encoding="utf-8"))
    opening = history_check(lesson02, lesson_id="lesson-02")
    check("history.lesson02_declared_and_evidenced", opening["status"] == "passed",
          " ".join(f"{item['rule']}:{item['detail'][:50]}" for item in opening["problems"])[:200])
    missing = copy.deepcopy(lesson02)
    missing.pop("history")
    check("history.missing_block_fails", history_check(missing, lesson_id="lesson-03")["status"] == "failed")
    check("history.lessons_fixed_before_the_rule_are_legacy",
          history_check(missing, lesson_id="lesson-01")["status"] == "legacy")
    uncited = copy.deepcopy(lesson02)
    uncited["shots"][0]["cues"][0]["history"].pop("sources")
    check("history.uncited_sentence_fails", any(item["rule"] == "evidence"
          for item in history_check(uncited, lesson_id="lesson-02")["problems"]))
    timed = {"fps": 30, "frames": 30000, "history_frames": 3000}
    check("history.length_is_not_held_against_the_source", _duration_ok(timed, [900, 990]))
    def _history_length(frames):
        return history_check(lesson02, lesson_id="lesson-02", timeline={
            "history_chapter": "历史背景",
            "shots": [{"course_board": {"chapter": "历史背景"}, "frames": frames}]})["status"]
    check("history.is_one_to_three_minutes",
          _history_length(59 * 30) == "failed" and _history_length(181 * 30) == "failed"
          and _history_length(60 * 30) == "passed" and _history_length(180 * 30) == "passed")
    check("history.lesson_proper_is_still_measured", not _duration_ok({**timed, "history_frames": 0}, [900, 990]))
    misplaced = copy.deepcopy(lesson02)
    misplaced["shots"].append(misplaced["shots"].pop(0))
    check("history.must_open_the_lesson", any(item["rule"] == "position"
          for item in history_check(misplaced, lesson_id="lesson-02")["problems"]))

    # A famous theorem next to the lesson's own may be named on a history shot
    # that says what keeps them apart, and nowhere else.
    unqualified = copy.deepcopy(lesson02)
    # the word that keeps the two theorems apart is gone from the whole shot
    unqualified["shots"][0] = json.loads(json.dumps(unqualified["shots"][0], ensure_ascii=False).replace("多项式", "多项"))
    check("history.famous_theorem_needs_the_contrast_on_the_same_shot",
          any(item["rule"] == "forbidden" for item in terminology_check(unqualified)["problems"]))
    elsewhere = copy.deepcopy(lesson02)
    elsewhere["shots"][1]["headline"] = "魏尔斯特拉斯逼近定理"
    handwritten = copy.deepcopy(lesson02)
    handwritten["shots"][0]["cues"][6]["caption"] = handwritten["shots"][0]["cues"][6]["caption"].replace("1950", "一九五零")
    check("terms.years_are_written_in_arabic_numerals",
          any(item["rule"] == "numerals" for item in terminology_check(handwritten)["problems"]))
    from spoken_math import spoken as _spoken
    check("terms.tts_still_reads_a_year_digit_by_digit",
          _spoken("他在1950年获奖。") == "他在一九五零年获奖。" and _spoken("x = 1950 + n") == "x 等于 1950 加 n")
    check("history.famous_theorem_stays_banned_outside_the_history",
          any(item["rule"] == "forbidden" for item in terminology_check(elsewhere)["problems"]))

    # Every registered term shows its English original in the subtitles.
    from term_qc import terminology_check
    lesson02 = json.loads((ROOT / "lessiondesign/lesson-02.json").read_text(encoding="utf-8"))
    check("terms.english_in_captions", not terminology_check(lesson02)["problems"])
    stripped = copy.deepcopy(lesson02)
    for shot in stripped["shots"]:
        shot["caption"] = "去掉所有英文后的字幕"
    problems = terminology_check(stripped)["problems"]
    check("terms.english_gate_detects_loss",
          any(item["rule"] == "english_caption" for item in problems))
    staged = copy.deepcopy(lesson02)
    staged["boards"][0]["chapter"] = "开场"
    problems = terminology_check(staged)["problems"]
    check("terms.chapter_name_rejects_stage_name",
          any(item["rule"] == "chapter_name" for item in problems))

    # The header's two lines share one size and differ by colour and weight:
    # the chapter name bold and mint, the headline regular and white.
    import tokens as _role_tokens
    from tokens import INK, MINT, ROLES
    check("type.header_lines_share_one_size",
          ROLES["chapter"]["size"] == ROLES["headline"]["size"] == 30
          and ROLES["formula"]["size"] == 28 and ROLES["statement"]["size"] == 30
          and ROLES["note"]["size"] == 26 and ROLES["formula_small"]["size"] < ROLES["formula"]["size"]
          and ROLES["chapter"]["weight"] == "BOLD" and ROLES["chapter"]["color"] == MINT
          and not ROLES["headline"].get("weight") and ROLES["headline"]["color"] == INK,
          f"chapter {ROLES['chapter']} / headline {ROLES['headline']}")
    check("type.weight_is_only_passed_to_text", "weight" not in _role_tokens.style("note")
          and _role_tokens.style("chapter")["weight"] == "BOLD")

    # The size table the course author reads in the skill must be the one the
    # renderer uses: it had stayed at an older scale after the roles changed.
    table = {}
    for line in (ROOT / ".agents" / "skills" / "math-course-video" / "references"
                 / "design-principles.md").read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 4 and cells[0].startswith("`") and cells[0].endswith("`"):
            digits = "".join(ch for ch in cells[2] if ch.isdigit())
            if digits:
                table[cells[0].strip("`")] = int(digits)
    mismatched = {role: (size, ROLES[role]["size"])
                  for role, size in table.items()
                  if role in ROLES and size != ROLES[role]["size"]}
    check("type.skill_table_matches_roles",
          set(table) >= set(ROLES) and not mismatched,
          f"table {table} / roles {{role: spec['size'] for role, spec in ROLES.items()}}"
          f" / mismatched {mismatched}")

    # The header's progress bar: one segment per chapter, each as long as that
    # chapter's share of the running time, whole pixels, the bar exactly its width.
    sys.path.insert(0, str(ROOT / "code" / "manim"))
    from tokens import HEADER, progress_lengths, UNITS_PER_PIXEL
    from tokens import header as tokens_header
    import math
    parts = [150, 900, 300, 3000, 200]
    bar = progress_lengths(parts)
    px = [round(value / UNITS_PER_PIXEL) for value in bar]
    whole = round((HEADER["bar_width"] - HEADER["bar_gap"] * (len(parts) - 1)) / UNITS_PER_PIXEL)
    share = sum(parts)
    check("progress.one_segment_per_chapter", len(bar) == len(parts))
    floor = round(HEADER["bar_min"] / UNITS_PER_PIXEL)
    check("progress.length_is_time_share",
          all(abs(length - value / share * whole) <= len(parts)
                  for value, length in zip(parts, px) if value / share * whole >= floor),
          " ".join(f"{value}:{length}px" for value, length in zip(parts, px)))
    check("progress.keeps_its_width", sum(px) == whole, f"{sum(px)}px of {whole}px")
    check("progress.spans_the_frame",
          abs(sum(bar) + HEADER["bar_gap"] * (len(bar) - 1) - 8 * 16 / 9) <= 2 * UNITS_PER_PIXEL
          and abs(HEADER["bar_y"] - (-4 + HEADER["bar_stroke"] * UNITS_PER_PIXEL / 2)) < 1e-9,
          f"segments and gaps span {sum(bar) + HEADER['bar_gap'] * (len(bar) - 1):.4f} of {8 * 16 / 9:.4f}")
    check("progress.pixel_exact", all(abs(value / UNITS_PER_PIXEL - round(value / UNITS_PER_PIXEL)) < 1e-6
                                      for value in bar))
    tiny = progress_lengths([9000, 30, 9000, 5])
    check("progress.short_chapter_stays_visible",
          [round(value / UNITS_PER_PIXEL) for value in tiny] ==
          [round(value / UNITS_PER_PIXEL) for value in progress_lengths([9000, 60, 9000, 5])])
    check("progress.never_below_minimum",
          min(round(value / UNITS_PER_PIXEL) for value in tiny) >= round(HEADER["bar_min"] / UNITS_PER_PIXEL))
    from pipeline import chapter_progress, validate as validate_lesson
    lesson02 = json.loads((ROOT / "lessiondesign/lesson-02.json").read_text(encoding="utf-8"))
    built = json.loads((ROOT / "newvideo/lesson-02/timeline.json").read_text(encoding="utf-8"))
    order, starts = [], []
    for shot in built["shots"]:
        name = (shot.get("course_board") or {}).get("chapter")
        if name and (not order or order[-1] != name):
            order.append(name)
            starts.append(shot["startFrame"])
    first = built["shots"][1].get("progress")
    check("progress.built_lesson_carries_it", first is not None,
          "the built lesson-02 has no progress: rebuild it")
    if first:
        px = [round(value / UNITS_PER_PIXEL) for value in first["segments"]]
        check("progress.built_one_segment_per_chapter", len(px) == len(order), f"{len(px)} for {len(order)} chapters")
        reached = [sum(px[:k + 1]) for k in range(len(px))]
        room = round((HEADER["bar_width"] - HEADER["bar_gap"] * (len(px) - 1)) / UNITS_PER_PIXEL)
        expected = [end / built["frames"] * room for end in starts[1:] + [built["frames"]]]
        check("progress.built_shows_the_timeline",
              all(abs(got - want) <= len(px) + 1 for got, want in zip(reached, expected)),
              " ".join(f"{name}:{value}px" for name, value in zip(order, px)))
        check("progress.built_index_is_chapter_order",
              all(shot["progress"]["index"] == order.index(shot["course_board"]["chapter"])
                  for shot in built["shots"] if (shot.get("course_board") or {}).get("chapter")))
        cards = {shot["id"]: shot.get("progress", {}).get("index") for shot in built["shots"]
                 if shot["id"] in ("card-open", "card-close")}
        check("progress.cards_carry_the_bar_too", cards == {"card-open": -1, "card-close": len(order) - 1}, str(cards))
        check("header.rejects_a_mismatching_bar", _raises(lambda: tokens_header("引子", "问题", 2, len(first["segments"]), first)))
        check("header.needs_the_measured_bar", _raises(lambda: tokens_header("引子", "问题", 1, 7)))
    wrong = copy.deepcopy(lesson02)
    wrong["shots"][0]["course_board"]["total"] = 6
    check("validate.rejects_wrong_chapter_count", _raises(lambda: validate_lesson(wrong)))
    wrong = copy.deepcopy(lesson02)
    wrong["shots"][5]["course_board"]["part"] = 4
    check("validate.rejects_wrong_chapter_position", _raises(lambda: validate_lesson(wrong)))

    # Spoken notation: the TTS never sees a raw formula, and a symbol the rewrite
    # does not know is reported instead of being guessed at.
    from spoken_math import speech_check, spoken
    check("spoken.reads_subscripts_and_greek",
          spoken("δ_k(x) = k^n η(kx)") == "德尔塔 下标 k 括号 x 括号 等于 k 的 n 次方 伊塔 括号 kx 括号",
          spoken("δ_k(x) = k^n η(kx)"))
    check("spoken.reads_braces_and_complement", "下标 德尔塔 比上 2" in spoken("B_{δ/2}(0)^c")
          and "的 c 次方" in spoken("B_{δ/2}(0)^c"), spoken("B_{δ/2}(0)^c"))
    check("spoken.knows_every_symbol_in_lesson02",
          not any(speech_check(cue["speech"]) for shot in lesson02["shots"] for cue in shot.get("cues", [shot])))
    check("spoken.lesson_override_wins", spoken("f^{-1}", {"f^{-1}": "f 逆"}) == "f 逆")
    check("spoken.unhandled_is_reported",
          speech_check("\\partial_\\nu u") == ["_"] and speech_check("\\unknowncmd{x}") == ["\\unknowncmd"],
          str(speech_check("\\partial_\\nu u")))

    # Narration register: a cue that restates its own clause, or speaks in
    # announcer phrases, is reported per shot.
    from speech_qc import register_problems, repeats
    check("speech.detects_restatement",
          any(item["kind"] == "restatement" for item in repeats("先看绝对值，再用卷积的定义。先看绝对值，再用卷积的定义，积分就出来了。")))
    check("speech.accepts_a_continuing_clause",
          not repeats("范数小于一时，因为范数小于一时函数恒为零，所以积分是零。"))
    check("speech.detects_announcer_register",
          any(kind == "announcer" for kind, _ in register_problems("换句话说，这一点很关键。")))
    check("speech.detects_a_ladder",
          any(kind == "ladder" for kind, _ in register_problems("首先固定 ε。其次选取 δ。最后取上确界。")))
    check("speech.accepts_plain_teaching",
          not register_problems("先固定 ε，再找 δ。这个 δ 对所有的 x 都管用。"))

    # The text roles are closed: a scene cannot invent a size or a colour.
    from tokens import ROLES, style
    check("tokens.unknown_role_rejected", _raises(lambda: style("subtitle")))
    check("tokens.roles_are_consistent",
          all({"size", "color"} <= set(value) for value in ROLES.values())
          and style("formula")["font_size"] == ROLES["formula"]["size"])
    check("tokens.header_is_one_place",
          HEADER["content_top"] < HEADER["headline_y"] < HEADER["chapter_y"] < 4.0,
          f"content {HEADER['content_top']} / headline {HEADER['headline_y']} / chapter {HEADER['chapter_y']}")

    # A focus entry that names nothing in its row is a lesson error, caught at
    # validation rather than as a silent gap in the rendered highlight.
    import copy as _copy
    focused = _copy.deepcopy(lesson02)
    for shot in focused["shots"]:
        for field in ("rows", "carry_rows"):
            for row in (shot.get("visual") or {}).get(field) or []:
                if isinstance(row, dict):
                    row.pop("focus", None)
    probe = next(shot for shot in focused["shots"] if shot.get("manim_scene") == "ScrollBoard"
                 and (shot["visual"].get("rows") or [None])[0])
    probe["visual"]["rows"] = [{"tex": "a + b", "focus": [{"at": 0.5, "part": "c"}]}]
    try:
        validate(focused)
        check("validate.focus_rejects_unknown_part", False, "a focus naming nothing passed")
    except ValueError as error:
        check("validate.focus_rejects_unknown_part", "focus.part" in str(error), str(error))
    probe["visual"]["rows"] = [{"tex": "a + b", "focus": [{"at": 1.4, "part": "a"}]}]
    try:
        validate(focused)
        check("validate.focus_rejects_late_at", False, "at > 1 passed")
    except ValueError as error:
        check("validate.focus_rejects_late_at", "focus.at" in str(error), str(error))

    # A proof step must be shown as a formula, not described in prose on the board.
    prose = _copy.deepcopy(lesson02)
    target = next(shot for shot in prose["shots"] if (shot.get("visual") or {}).get("rows"))
    target["visual"]["rows"] = ["text:球内：函数值的差小于 ε，所以积分 ≤ ε"]
    try:
        validate(prose)
        check("validate.rejects_prose_that_states_maths", False, "a prose proof step passed")
    except ValueError as error:
        check("validate.rejects_prose_that_states_maths", "states mathematics" in str(error), str(error))

    def _relink(lesson):
        """Recompute carry_rows/scroll_start so the board chain stays valid."""
        previous, chapter = None, None
        for shot in lesson["shots"]:
            visual = shot.get("visual") or {}
            current = (shot.get("course_board") or {}).get("chapter")
            if current != chapter:
                previous = None
            chapter = current
            if visual.get("rows") or visual.get("carry_rows"):
                visual["carry_rows"] = list(previous or [])
                visual["scroll_start"] = len(visual["carry_rows"])
                previous = [r["tex"] if isinstance(r, dict) else r
                            for r in visual["carry_rows"] + (visual.get("rows") or [])]

    # A focus part that ends on a spacing command cannot be isolated by Manim.
    spaced = _copy.deepcopy(lesson02)
    # Use a shot at the head of a board, so the carry-chain gate does not fire first
    # when this test replaces the shot's rows.
    row = next(shot for shot in spaced["shots"]
               if shot.get("manim_scene") == "ScrollBoard"
               and (shot.get("visual") or {}).get("rows")
               and not (shot["visual"].get("carry_rows")))
    row["visual"]["rows"] = [{
        "tex": r"f(x)\,dy", "focus": [{"at": 0.5, "part": r"f(x)\,"}]}]
    # Keep the board chain valid so the spacing check is the one that fires.
    _relink(spaced)
    try:
        validate(spaced)
        check("validate.rejects_focus_on_spacing_edge", False, "a focus on a spacing edge passed")
    except ValueError as error:
        check("validate.rejects_focus_on_spacing_edge", "spacing command" in str(error), str(error))

    # A scrolling board must continue the previous shot's board exactly.
    broken = _copy.deepcopy(lesson02)
    chain = next(shot for shot in broken["shots"]
                 if len((shot.get("visual") or {}).get("carry_rows") or []) > 1)
    chain["visual"]["carry_rows"] = chain["visual"]["carry_rows"][:-1]
    chain["visual"]["scroll_start"] = len(chain["visual"]["carry_rows"])
    try:
        validate(broken)
        check("validate.rejects_broken_carry_chain", False, "a stale carry chain passed")
    except ValueError as error:
        check("validate.rejects_broken_carry_chain", "carry_rows do not continue" in str(error), str(error))

    # A board whose animation only names its shots has not been designed.
    from board_plan import check_boards
    thin = _copy.deepcopy(lesson02)
    thin["boards"][0]["animation"] = "定格画板：第一步；定格画板：第二步"
    problems = check_boards(thin)
    check("boards.reject_animation_that_only_names_shots",
          any("only lists the shots" in problem for problem in problems))

    # Hue is identity: a formula is cut so every known object can take its own
    # colour, and the cuts change neither the text nor a LaTeX group.
    from tokens import split_math
    rows = [row for shot in lesson02["shots"] for row in (shot.get("visual") or {}).get("rows", [])]
    roundtrip, focused = True, True
    for row in rows:
        tex = row["tex"] if isinstance(row, dict) else row
        if tex.startswith("text:"):
            continue
        parts = [entry["part"] for entry in row.get("focus", [])] if isinstance(row, dict) else []
        pieces = split_math(tex, parts)
        roundtrip = roundtrip and "".join(text for text, _ in pieces) == tex
        for part in parts:
            run = any("".join(text for text, _ in pieces[start:]).startswith(part)
                      for start in range(len(pieces)))
            focused = focused and run
    check("identity.cut_keeps_the_formula", roundtrip)
    check("identity.focus_is_a_run_of_pieces", focused)
    coloured = dict(split_math(r"|f(x) - (\delta_k * f)(x)| < \varepsilon"))
    check("identity.colours_each_object",
          coloured.get("f") == "#6fa8ff" and coloured.get("\\delta_k") == "#ff8570"
          and coloured.get("\\varepsilon") == "#ffcf5c", str(coloured))
    script = dict(split_math(r"B_\varepsilon(0)^c"))
    check("identity.keeps_a_subscript_whole", "\\varepsilon" not in script, str(script))

    # A scene file that writes its own sizes or colours leaves the type system.
    import tempfile as _tempfile
    literal = _copy.deepcopy(lesson02)
    for shot in literal["shots"]:
        shot["manim_module"] = "literal-scenes.py"
    with _tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "literal-scenes.py").write_text("x = Text('a', font_size=34, color=\"#ff0000\")\n", encoding="utf-8")
        try:
            validate(literal, folder)
            check("validate.rejects_scene_literals", False, "a scene with literals passed")
        except ValueError as error:
            check("validate.rejects_scene_literals", "type system" in str(error), str(error)[:120])
        (folder / "literal-scenes.py").write_text("x = formula('a')\n", encoding="utf-8")
        try:
            validate(literal, folder)
            check("validate.accepts_a_clean_scene", True)
        except ValueError as error:
            check("validate.accepts_a_clean_scene", False, str(error)[:120])

    # Every lesson opens with a title card that states its subject and question,
    # and closes with the title and the line the lesson followed. The pipeline
    # adds both; no lesson can forget them, and a lesson with no `cards` still
    # gets its title.
    from pipeline import CARD_FRAMES, card_lines, card_shots
    cards = card_shots(lesson02)
    check("cards.open_and_close_every_lesson",
          [card["id"] for card in cards] == ["card-open", "card-close"]
          and all(card["frames"] == CARD_FRAMES and not card.get("speech")
                  and card["card"]["title"] == lesson02["title"] for card in cards),
          str([(card["id"], card["frames"]) for card in cards]))
    check("cards.take_their_text_from_the_spec",
          cards[0]["card"]["line"] == card_lines(lesson02["cards"]["opening"]["question"])
          and cards[1]["card"]["line"] == lesson02["cards"]["closing"]["note"]
          and len(cards[1]["card"]["line"]) == 3, str(cards[1]["card"]))
    from pipeline import ordered_shots
    ordered = ordered_shots(lesson02)
    check("cards.open_first_and_close_last",
          [shot["id"] for shot in (ordered[0], ordered[-1])] == ["card-open", "card-close"]
          and ordered[1:-1] == lesson02["shots"] and len(ordered) == len(lesson02["shots"]) + 2,
          f"{len(ordered)} shots")
    bare = card_shots({"title": "只有标题", "shots": []})
    check("cards.title_alone_is_enough", bare[0]["card"]["title"] == "只有标题"
          and bare[1]["card"]["line"] == [])
    check("cards.pass_the_layout_gate",
          all(not layout_qc.check_shot({**card, "voiceCues": []}, ROOT / "code/manim/cards.py")
              for card in cards))
    check("cards.and_scenes_have_no_literals", not scene_source_problems(lesson02), str(scene_source_problems(lesson02)[:2]))
    nontext = _copy.deepcopy(lesson02)
    nontext["cards"]["opening"]["question"] = [1]
    check("cards.validate_rejects_non_text", _raises(lambda: validate(nontext)))

    # A page is written from the top down. The camera opens at its home position
    # with the first row just under the header, and moves up only when the row
    # being written would fall below the page. The first line used to be written
    # down in the lower third of an otherwise empty board.
    import tempfile as _tmp_cards
    page_rows = [rf"a_{n} + b_{n} = c_{n}" for n in range(1, 19)]
    for name, rows in (("short", page_rows[:2]), ("long", page_rows)):
        shot = {"id": f"page-{name}", "headline": "推导", "frames": 1500, "renderer": "manim", "manim_scene": "ScrollBoard",
                "course_board": {"chapter": "定理的证明", "part": 6, "total": 7, "items": ["推导"]},
                "progress": {"segments": [0.2] * 7, "index": 5},
                "visual": {"carry_rows": [], "rows": rows, "scroll_start": 0},
                "cue_timing": [{"from": 0, "frames": 1500}]}
        page = scene_module.ScrollBoard()
        with _tmp_cards.TemporaryDirectory() as tmp:
            shot_path = Path(tmp) / "shot.json"
            shot_path.write_text(json.dumps(shot), encoding="utf-8")
            os.environ["LESSON_SHOT"] = str(shot_path)
            try:
                layout_qc._final_state(page)
                frame, home = page.camera.frame, 0.0
                first = page.rows[0].get_top()[1] - frame.get_y() - page.TOP
                last = page.rows[-1].get_bottom()[1] - frame.get_bottom()[1] - page.CLEAR
                gone = page.rows[0].get_top()[1] - frame.get_top()[1]
                if name == "short":
                    ok = (abs(frame.get_y() - home) < 1e-6 and abs(first) < 1e-6
                          and not layout_qc.check_shot({**shot, "voiceCues": []}, ROOT / "lessiondesign/lesson-02-scenes.py"))
                    detail = f"camera {frame.get_y():.2f} home {home:.2f}, first row {first:.2f} off its place under the header"
                else:
                    ok = (frame.get_y() < home - 1e-6 and last > 0 and gone > 0
                          and not layout_qc.check_shot({**shot, "voiceCues": []}, ROOT / "lessiondesign/lesson-02-scenes.py"))
                    detail = (f"camera {frame.get_y():.2f} home {home:.2f}, last row {last:.2f} above "
                              f"the footer, first row {gone:.2f} past the top")
                check(f"scroll_board.page_written_from_the_top_down({name})", ok, detail)
            except Exception as error:  # noqa: BLE001 - reported as a failed check
                check(f"scroll_board.page_written_from_the_top_down({name})", False, str(error)[:160])

    # Pointing at a term lights that term gold and leaves the rest of the line as
    # it is: a highlight adds light, it does not dim everything beside it.
    import inspect as _inspect
    import tokens as _tokens
    body = _inspect.getsource(scene_module.ScrollBoard._play_focus)
    check("focus.lights_the_part_and_dims_nothing",
          "DIMMED" not in body and "set_opacity" not in body and not hasattr(_tokens, "DIMMED"),
          "a focus must only recolour the part it names")

    # A board is shown at the size its roles give it and is never enlarged to fill
    # the frame: smaller type is for holding more of an argument on one page, and
    # the layout gate does not report a board that leaves room around its content.
    from manim import Scene as _Scene, Square
    import layout_qc as _layout_qc
    board = _Scene()
    before = {id(mobject) for mobject in board.mobjects}
    square = Square(side_length=1)
    board.add(square)
    _role_tokens.fill_frame(board, before)
    check("layout.board_is_never_enlarged", abs(square.width - 1) < 1e-6, f"a 1-unit square became {square.width:.2f}")
    check("layout.fill_is_not_a_rule", not hasattr(_layout_qc, "FILL"), "the frame-fill rule is gone")

    # Scaffold produces a valid, compiling lesson.
    from scaffold import create
    with tempfile.TemporaryDirectory() as tmp:
        try:
            spec, targets = create("lesson-selftest", "自测课", tmp, url="https://www.youtube.com/watch?v=x")
            validate(spec)
            check("scaffold.valid_spec", True)
            check("scaffold.scene_compiles", targets["lesson-selftest-scenes.py"].is_file())
            # The skeleton carries the chapter and its shape; the years, the
            # evidence and the length are what the editor writes, and the gate
            # then refuses the placeholders (order, length) until they are real.
            skeleton = history_check(spec, lesson_id="lesson-selftest")
            check("scaffold.has_history_skeleton",
                  spec["shots"][0]["course_board"]["chapter"] == "历史背景"
                  and [item["rule"] for item in skeleton["problems"]] == ["order", "length"],
                  " ".join(f"{item['rule']}:{item['detail'][:60]}" for item in skeleton["problems"])[:200])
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
