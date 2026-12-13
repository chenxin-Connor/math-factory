"""The history opening: where the question came from, when and by whom it was
answered, how, and where it stands today, before the lesson proper begins.

Every lesson opens, after its title card and before its first teaching chapter,
with one board that tells this story (``history`` in the spec). It is content the
source video does not carry, so it is held to its own evidence: a narration
that names a year must say where the year comes from.

The spec declares the chapter and its bibliography::

    "history": {
      "chapter": "历史背景",
      "sources": [{"id": "weierstrass-1885", "title": "…", "url": "https://…"}]
    }

and every cue of a history shot cites what it says::

    {"speech": "…", "caption": "…",
     "history": {"year": 1885, "sources": ["weierstrass-1885"]}}

Rules
 declared    the lesson carries a history block with a bibliography
 position    the history chapter is the first chapter, and none of its shots
              claims a source timestamp (the source does not contain it)
 evidence    every cue has a year (int, ascending) or is the single closing
              "today" cue (year null), and cites declared sources
 length      the opening runs MIN_SECONDS..MAX_SECONDS

Lessons fixed before the rule existed (``LEGACY_WITHOUT_HISTORY``) are reported
as ``legacy`` and pass; nothing is added to that list.

    python code/history_qc.py lessiondesign/lesson-02.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HISTORY_CHAPTER = "历史背景"
LEGACY_WITHOUT_HISTORY = frozenset({"lesson-01", "lesson-01-v2", "lesson"})
# The course owner's range for the history chapter (2026-12-13): one to three
# minutes. The chapter is an addition, so a lesson with it runs longer than its
# source; that is expected and the lesson's own content is never compressed to
# make room for it.
MIN_SECONDS, MAX_SECONDS = 60.0, 180.0
MIN_DISTINCT_YEARS = 3
CHARS_PER_SECOND = 4.0     # only used before a measured timeline exists
RULES = ["declared", "position", "evidence", "order", "sources", "length"]


def history_chapter(lesson: dict) -> str:
    return ((lesson.get("history") or {}).get("chapter") or HISTORY_CHAPTER) if lesson.get("history") else HISTORY_CHAPTER


def _is_history(shot: dict, chapter: str) -> bool:
    return (shot.get("course_board") or {}).get("chapter") == chapter


def history_shots(lesson: dict) -> list[dict]:
    """The shots of the history chapter, in order. When the spec declares no
    chapter label of its own, the default label is matched, so a lesson written
    without the block still reports where it would have had to put it."""
    return [shot for shot in lesson.get("shots", []) if _is_history(shot, history_chapter(lesson))]


def history_frames(timeline: dict) -> int:
    """Frames the measured timeline spends in the history chapter. The pipeline
    records the chapter's label in the timeline, because a lesson is free to
    name the chapter something else."""
    chapter = timeline.get("history_chapter")
    if chapter is None:
        return 0
    return sum(shot.get("frames", 0) for shot in timeline.get("shots", [])
               if _is_history(shot, chapter))


def history_seconds(lesson: dict, timeline: dict | None = None) -> tuple[float, bool]:
    """(seconds, measured) of the history chapter."""
    shots = history_shots(lesson)
    if timeline is not None:
        fps = timeline.get("fps", 30)
        return history_frames(timeline) / fps, True
    seconds = 0.0
    for shot in shots:
        cues = shot.get("cues") or [shot]
        seconds += sum(len(re.sub(r"\s", "", cue.get("speech", ""))) for cue in cues) / CHARS_PER_SECOND
        seconds += shot.get("pause_ms", 0) / 1000
    return seconds, False


def history_check(lesson: dict, lesson_id: str | None = None, timeline: dict | None = None) -> dict:
    """Run the rules against one lesson. ``timeline`` is the measured timeline
    when there is one (verify); before the build the length is estimated."""
    chapter = history_chapter(lesson)
    shots = history_shots(lesson)
    seconds, measured = history_seconds(lesson, timeline)
    report = {"status": "failed", "chapter": chapter, "shots": [shot["id"] for shot in shots],
              "sources": [], "seconds": round(seconds, 1), "measured": measured, "problems": []}
    problems = report["problems"]

    def fail(rule, where, detail):
        problems.append({"rule": rule, "where": where, "detail": detail})

    history = lesson.get("history")
    if not history and (lesson_id or lesson.get("id")) in LEGACY_WITHOUT_HISTORY:
        return {**report, "status": "legacy"}
    if not isinstance(history, dict) or not isinstance(history.get("sources"), list) or not history["sources"]:
        fail("declared", lesson.get("title", "spec"), "缺少 history：片头卡之后、引子之前要有历史背景一章，并附文献列表 sources")
        sources = {}
    else:
        sources = {}
        for index, source in enumerate(history["sources"]):
            missing = [field for field in ("id", "title", "url") if not isinstance(source.get(field), str) or not source[field].strip()]
            if missing:
                fail("sources", f"history.sources[{index}]", f"文献缺少 {'、'.join(missing)}（每条文献要有 id、title、url）")
            elif source["id"] in sources:
                fail("sources", f"history.sources[{index}]", f"文献 id 重复：{source['id']}")
            else:
                sources[source["id"]] = source
        report["sources"] = list(sources)

    # Position: the first chapter of the lesson, contiguous, never claiming a
    # span of the source.
    all_shots = lesson.get("shots", [])
    if shots:
        expected = [shot["id"] for shot in all_shots if _is_history(shot, chapter)]
        if all_shots[:len(shots)] != shots:
            fail("position", chapter, "历史背景必须排在最前面：片头卡之后、引子之前，各镜头连续")
        for shot in shots:
            if shot.get("source"):
                fail("position", shot["id"], "历史背景是补充讲解，原片里没有这一段，不能标 source 时间戳")
    else:
        fail("declared", chapter, "没有属于历史背景章的镜头")

    # Evidence on every cue, and the years in order.
    years = []
    for shot in shots:
        cues = shot.get("cues")
        where = shot["id"]
        if not cues:
            fail("evidence", where, "历史背景的镜头要按句拆成 cues，每句标注年份与文献")
            continue
        for index, cue in enumerate(cues):
            place = f"{where}.cues[{index}]"
            evidence = cue.get("history")
            if not isinstance(evidence, dict):
                fail("evidence", place, "这一句缺少 history: {year, sources}")
                continue
            year, cited = evidence.get("year"), evidence.get("sources")
            if year is None:
                if index != len(cues) - 1:
                    fail("order", place, "只有最后一句（现状）可以不写年份")
            elif type(year) is not int or not 1000 <= year <= 2100:
                fail("evidence", place, f"history.year 应为一个年份的整数，现在是 {year!r}")
            else:
                years.append((year, place))
            if not isinstance(cited, list) or not cited or not all(isinstance(item, str) for item in cited):
                fail("evidence", place, "history.sources 必须是文献 id 的非空列表")
            else:
                unknown = [item for item in cited if item not in sources]
                if unknown:
                    fail("evidence", place, f"引用了未在 history.sources 中登记的文献：{', '.join(unknown)}")
    ordered = [year for year, _ in years]
    if ordered != sorted(ordered):
        fail("order", chapter, "年份要按时间先后排列")
    if len(set(ordered)) < MIN_DISTINCT_YEARS:
        fail("order", chapter, f"历史背景至少要讲到 {MIN_DISTINCT_YEARS} 个不同年份（问题的提出、解决的过程）")

    if shots and not MIN_SECONDS <= seconds <= MAX_SECONDS:
        fail("length", chapter, f"历史背景 {seconds:.0f} 秒，应在 {MIN_SECONDS:.0f}–{MAX_SECONDS:.0f} 秒之间")

    failed = {item["rule"] for item in problems}
    report["status"] = "failed" if problems else "passed"
    report["rules"] = [rule for rule in RULES if rule not in failed]
    return report


if __name__ == "__main__":
    path = Path(sys.argv[1])
    spec = json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(history_check(spec, lesson_id=path.stem), ensure_ascii=False, indent=2))
