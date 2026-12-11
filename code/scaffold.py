"""Start a new lesson from the standing template.

    python code/pipeline.py scaffold lesson-03 --title "…" --url https://… 
    python code/pipeline.py scaffold lesson-04 --title "…" --media ../origin.mp4

Writes <id>.pipeline.json, <id>.json and <id>-scenes.py in lessiondesign/. The
generated spec already validates; the teaching content is the editor's work.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "code/templates"
ID = re.compile(r"[a-z][a-z0-9_-]*\Z")


def create(lesson_id, title, folder, url=None, media=None, knowledge=None, asr_language=None):
    if not ID.fullmatch(lesson_id):
        raise ValueError("A lesson id is lowercase letters, digits, - and _ (for example lesson-03).")
    if not (url or media):
        raise ValueError("Pass --url or --media so the source archive can be created.")
    if not title or not title.strip():
        raise ValueError("Pass --title: the lesson title is used in the spec and the knowledge base.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    targets = {name: folder / name for name in (
        f"{lesson_id}.pipeline.json", f"{lesson_id}.json", f"{lesson_id}-scenes.py")}
    for path in targets.values():
        if path.exists():
            raise FileExistsError(f"{path} already exists: pick a new lesson id or edit that lesson.")

    manifest = json.loads((TEMPLATES / "lesson.pipeline.json").read_text(encoding="utf-8"))
    reference = manifest["reference"]
    if media:
        reference.pop("url", None)
        reference["media"] = str(Path(media).resolve())
    else:
        reference["url"] = url
    if asr_language:
        reference["asr_language"] = asr_language
    else:
        reference.pop("asr_language", None)
    manifest["knowledge_base"] = f"../obsidian/{knowledge or title}"
    manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2)
    manifest_text = manifest_text.replace("__ID__", lesson_id).replace("__KNOWLEDGE__", knowledge or title)
    targets[f"{lesson_id}.pipeline.json"].write_text(manifest_text + "\n", encoding="utf-8")

    spec_text = (TEMPLATES / "lesson.json").read_text(encoding="utf-8")
    spec_text = spec_text.replace("__ID__", lesson_id).replace("__TITLE__", title.strip())
    targets[f"{lesson_id}.json"].write_text(spec_text, encoding="utf-8")
    spec = json.loads(spec_text)

    scenes = (TEMPLATES / "lesson-scenes.py").read_text(encoding="utf-8").replace("__ID__", lesson_id)
    targets[f"{lesson_id}-scenes.py"].write_text(scenes, encoding="utf-8")
    compile(scenes, str(targets[f"{lesson_id}-scenes.py"]), "exec")
    return spec, targets


def report(lesson_id, targets):
    steps = [
        f"--stage source    建立原片档案与转写",
        f"--stage knowledge  写知识点地图（先读转写，再改教案）",
        f"--stage preview    听时长与语速，8–10 分钟是硬性区间",
        f"--stage build      Manim + 本地 TTS + Remotion 合成",
        f"--stage verify     全部自动关卡：同步、运动、版面、术语、知识库",
        f"--stage review    人工审片，批注必须验收",
        f"--stage ship       签收后才算可交付",
    ]
    lines = [f"已创建 {lesson_id}："] + [f"  {path}" for path in targets.values()] + ["", "接下来："]
    lines += [f"  python code/pipeline.py course lessiondesign/{lesson_id}.pipeline.json {step}"
              for step in steps]
    return "\n".join(lines)
