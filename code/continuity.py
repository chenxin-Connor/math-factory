"""One board per idea: report chapters that look like a slide deck.

A chapter that hands three related facts to three separate full-frame shots, each
starting from an empty board, reads as page flipping: the viewer re-finds the
picture on every cut. The fix is one board that reveals the facts in place, with
the later shots carrying what the earlier ones drew.

The gate cannot see taste, so this is an advisory in the QC report, not a failure:
it names the chapters whose full-frame shots never carry the previous picture.
"""
from __future__ import annotations


def continuity_check(lesson: dict) -> dict:
    chapters: list[dict] = []
    for shot in lesson.get("shots", []):
        chapter = (shot.get("course_board") or {}).get("chapter") or shot["id"]
        if not chapters or chapters[-1]["chapter"] != chapter:
            chapters.append({"chapter": chapter, "shots": []})
        chapters[-1]["shots"].append(shot)

    risks = []
    for group in chapters:
        full = [shot for shot in group["shots"] if shot.get("manim_full_frame")]
        if len(full) < 3:
            continue
        carried = [shot for shot in full
                    if (shot.get("visual") or {}).get("carry")
                    or (shot.get("visual") or {}).get("carry_text")]
        if not carried:
            risks.append({
                "chapter": group["chapter"],
                "shots": [shot["id"] for shot in full],
                "detail": (f"{len(full)} 个全屏镜头各自从空白板开始；考虑合并成一块板，"
                           "用 carry 带着上一镜的内容，并逐条揭示"),
            })
    return {
        "chapters": len(chapters),
        "flip_risk": risks,
        "advice": ("每个知识模块占一块板：相关内容在同一画面上逐条长出来，"
                   "用 Transform 与高亮表达变化，换板只发生在章节或对象改变时"
                   if risks else "章节内的全屏镜头有延续画面，未发现明显的翻页式结构"),
    }
