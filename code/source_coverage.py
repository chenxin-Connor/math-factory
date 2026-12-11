"""Did the lesson walk the source, or skip stretches of it?

The transcript is the authority: the lesson must follow the source's order and
keep its content. A shot cites the moments it covers with `source` timestamps;
this gate reads the knowledge base's chapter spans and checks that the cited
moments cover each chapter, with no silent stretch longer than MAX_GAP_SECONDS.

A lesson that declares `"fidelity": "full"` fails the build on a gap. A lesson
without the declaration only gets the report, so older courses stay buildable.
"""
from __future__ import annotations

import re

MAX_GAP_SECONDS = 120.0
_TIME = re.compile(r"^(?:(\d+):)?(\d+(?:\.\d+)?)$")


def _seconds(value) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None
    found = _TIME.match(value.strip())
    if not found:
        return None
    minutes, seconds = found.groups()
    return (float(minutes or 0) * 60) + float(seconds)


def _chapter_of(shot: dict) -> str:
    return (shot.get("course_board") or {}).get("chapter") or shot["headline"]


def source_coverage_check(lesson: dict, knowledge: dict | None) -> dict:
    chapters = (knowledge or {}).get("chapters") or []
    by_chapter: dict[str, list[dict]] = {}
    for shot in lesson.get("shots", []):
        by_chapter.setdefault(_chapter_of(shot), []).append(shot)

    problems, gaps = [], []
    for chapter in chapters:
        label = chapter.get("label")
        if not chapter.get("transcript"):
            continue  # no spoken source to cover (a farewell, a title card)
        shots = by_chapter.get(label, [])
        if not shots:
            problems.append({"chapter": label, "detail": "本章没有对应的镜头"})
            continue
        moments = sorted({value for shot in shots
                          for value in (_seconds(item) for item in shot.get("source", []))
                          if value is not None})
        if not moments:
            problems.append({"chapter": label,
                             "detail": "本章镜头没有标注 source 时间戳，无法核对原稿覆盖"})
            continue
        start, end = float(chapter["start"]), float(chapter["end"])
        points = [start, *moments, end]
        widest = max((b - a for a, b in zip(points, points[1:])), default=0.0)
        gaps.append({"chapter": label, "widest_uncovered_seconds": round(widest, 1)})
        if widest > MAX_GAP_SECONDS:
            problems.append({"chapter": label,
                             "detail": f"有 {widest:.0f} 秒的原片内容没有镜头覆盖（上限 {MAX_GAP_SECONDS:.0f} 秒）"})
    return {"fidelity": lesson.get("fidelity", "advisory"),
            "chapters": len(chapters), "gaps": gaps,
            "max_gap_seconds": max((gap["widest_uncovered_seconds"] for gap in gaps), default=0.0),
            "problems": problems}
