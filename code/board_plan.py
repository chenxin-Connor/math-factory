"""The board plan: what is on each board, how it is laid out, and how it moves.

Planning a lesson starts here, before a single shot is written. A board is one
screen that carries one idea cluster through several spoken beats; related facts
appear on it one by one, the picture transforms in place, and the board changes
only when the chapter or the object under discussion changes.

    python code/board_plan.py lessiondesign/lesson-02.json          # report
    python code/board_plan.py lessiondesign/lesson-02.json --write  # draft into spec

The draft groups existing shots by chapter and proposes a board per chapter; it
is a starting point for the editor, who decides the real layout and the animation
for each board.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ID = re.compile(r"[a-z][a-z0-9_-]*\Z")
LAYOUTS = ("rows", "left-right", "top-bottom", "replace")


def _chapter(shot: dict) -> str:
    return (shot.get("course_board") or {}).get("chapter") or shot["headline"]


def _dedup(items):
    seen, kept = set(), []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            kept.append(item)
    return kept


def draft_boards(lesson: dict) -> list[dict]:
    """Propose one board per chapter from the shots that already exist."""
    groups: list[dict] = []
    for shot in lesson["shots"]:
        chapter = _chapter(shot)
        if not groups or groups[-1]["chapter"] != chapter:
            groups.append({"chapter": chapter, "shots": []})
        groups[-1]["shots"].append(shot)

    boards = []
    for index, group in enumerate(groups, 1):
        shots = group["shots"]
        items = _dedup([item for shot in shots
                        for item in ((shot.get("course_board") or {}).get("items") or [])])
        items = items or _dedup([shot["headline"] for shot in shots])
        full = [shot for shot in shots if shot.get("manim_full_frame")]
        if len(full) >= 3:
            layout = "rows"
        elif full and len(shots) >= 2:
            layout = "left-right"
        else:
            layout = "replace"
        beats = []
        for shot in shots:
            diagram = (shot.get("visual") or {}).get("diagram")
            beats.append(f"{diagram}：{shot['headline']}" if diagram else f"定格画板：{shot['headline']}")
        boards.append({
            "id": f"b{index:02d}",
            "chapter": group["chapter"],
            "layout": layout,
            "purpose": ((shots[0].get("course_board") or {}).get("note") or shots[0]["headline"]),
            "items": items[:6],
            "animation": "；".join(beats),
            "shots": [shot["id"] for shot in shots],
        })
    return boards


def check_boards(lesson: dict) -> list[str]:
    """Every problem that makes the plan unusable as a shot list."""
    problems = []
    boards = lesson.get("boards")
    if not isinstance(boards, list) or not boards:
        return ["boards is missing or empty: plan the boards before writing the shots."]
    shot_ids = {shot["id"] for shot in lesson["shots"]}
    covered: dict[str, str] = {}
    used = set()
    for board in boards:
        where = board.get("id", "?")
        if not isinstance(board, dict):
            problems.append("boards: every board must be an object.")
            continue
        if not isinstance(board.get("id"), str) or not ID.fullmatch(board["id"]):
            problems.append(f"{where}: board id must be lowercase letters, digits, - or _.")
        elif board["id"] in used:
            problems.append(f"{board['id']}: repeated board id.")
        used.add(board.get("id"))
        for field in ("chapter", "purpose", "animation"):
            if not isinstance(board.get(field), str) or not board[field].strip():
                problems.append(f"{where}: {field} must be nonempty text.")
        if board.get("layout") not in LAYOUTS:
            problems.append(f"{where}: layout must be one of {', '.join(LAYOUTS)}.")
        # An animation that only names the shots ("定格画板：A；定格画板：B") describes
        # nothing: it is what a plan looks like when nobody designed the picture.
        # The board must say what moves and how, or the lesson reads as a slide deck.
        animation = board.get("animation", "")
        # A scaffold's placeholder (【…】) is an instruction to the editor, not a
        # plan; validation of the scaffold must pass, so it is left alone here.
        beats = [part.strip() for part in re.split("[；;]", animation) if part.strip()]
        placeholder = animation.strip().startswith("【") and animation.strip().endswith("】")
        if beats and not placeholder and all(
                re.match(r"^(定格画板|静态|无动画|none)\s*[:：]", beat, re.I) for beat in beats):
            problems.append(
                f"{where}: animation only lists the shots ({beats[0][:24]}…). Say what the "
                "board shows and how it changes — which object moves, transforms or "
                "gets highlighted, and on which spoken beat.")
        items = board.get("items")
        if not isinstance(items, list) or not items or any(
                not isinstance(item, str) or not item.strip() for item in items):
            problems.append(f"{where}: items must be a nonempty list of text, in reveal order.")
        shots = board.get("shots")
        if not isinstance(shots, list) or not shots:
            problems.append(f"{where}: shots must be a nonempty list of shot ids.")
            continue
        for name in shots:
            if name not in shot_ids:
                problems.append(f"{where}: unknown shot {name}.")
            elif name in covered:
                problems.append(f"{where}: shot {name} is already on board {covered[name]}.")
            covered.setdefault(name, board.get("id"))
    missing = sorted(shot_ids - set(covered))
    if missing:
        problems.append("shots without a board: " + ", ".join(missing) + ".")
    for board in boards:
        if not isinstance(board, dict):
            continue
        for name in board.get("shots") or []:
            shot = next((item for item in lesson["shots"] if item["id"] == name), None)
            chapter = (shot or {}).get("course_board", {}).get("chapter") if shot else None
            if chapter and chapter != board.get("chapter"):
                problems.append(f"{board.get('id')}: board chapter {board.get('chapter')!r} "
                                f"does not match shot {name} chapter {chapter!r}.")
    return problems


def report(lesson: dict) -> str:
    boards = lesson.get("boards") or draft_boards(lesson)
    lines = [f"{len(boards)} 块板，{sum(len(board['shots']) for board in boards)} 个镜头"]
    for board in boards:
        lines.append(f"  {board['id']}  {board['chapter']}  [{board['layout']}]  "
                     f"{len(board['shots'])} 镜  {' / '.join(board['items'][:3])}")
    return "\n".join(lines)


def write(lesson: dict, path: Path) -> None:
    lesson = dict(lesson)
    boards = lesson.get("boards") or draft_boards(lesson)
    rebuilt = {}
    for key, value in lesson.items():
        if key == "boards":
            continue
        rebuilt[key] = value
        if key == "teaching_sequence":
            rebuilt["boards"] = boards
    if "boards" not in rebuilt:
        rebuilt["boards"] = boards
    path.write_text(json.dumps(rebuilt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    path = Path(args[0])
    lesson = json.loads(path.read_text(encoding="utf-8"))
    if "--write" in args:
        write(lesson, path)
        print(f"drafted boards into {path}")
        return 0
    print(report(lesson))
    problems = check_boards(lesson)
    for problem in problems:
        print("  !", problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
