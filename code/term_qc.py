"""Terminology gate: keeps the maths in a course strictly correct.

A lesson can look polished and still be mathematically sloppy: a norm written
|x| in R^n, a theorem stated without its quantifiers, or a term that never names
its standard form. Those mistakes survive every other gate because they are
invisible in a contact sheet. This gate reads the lesson specification and the
scene source and reports them before the video is exported.

The lesson declares its own glossary under ``terms``:

    "terms": {
        "norm_notation": "\\\\|x\\\\|",
        "entries": [
            {"zh": "标准磨光子", "en": "standard mollifier",
             "aliases": ["磨光子"], "kind": "object"}
        ],
        "forbidden": [
            {"pattern": "\\\\|x\\\\|", "why": "R^n 中的范数应写 ‖x‖，|x| 只用于实数绝对值"},
            {"pattern": "魏尔斯特拉斯逼近定理", "why": "本课证的是用 C^∞ 函数一致逼近，不是多项式逼近"}
        ]
    }

Rules
1 registration  every concept carries an English original and a notation
2 naming       every concept name is a registered standard name (or alias)
3 forbidden    no forbidden pattern appears in the narration, captions or scenes
4 notation     concepts that live on R^n use the declared norm notation
5 quantifiers  a theorem concept states its quantifiers
6 chapter_name  a chapter label names content, never a production stage such as 开场
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def _walk(node, path=""):
    """Yield (path, string) for every string in a nested spec."""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _walk(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _walk(value, f"{path}[{index}]")


def _corpus(spec, scene_dir=None):
    """Every string a viewer can read or hear, plus the scene source."""
    terms = spec.get("terms", {})
    entries = []
    for path, text in _walk(spec):
        if path.startswith("terms") or ".distinguished_from" in path or path.startswith("history.sources"):
            continue  # the glossary, its declared contrasts and the bibliography are not course content
        entries.append((path, text))
    for shot in spec.get("shots", []):
        module = shot.get("manim_module")
        if not module:
            continue
        base = scene_dir or (spec.parent if hasattr(spec, "parent") else Path("."))
        candidate = (base / module).resolve()
        if candidate.is_file():
            entries.append((candidate.name, candidate.read_text(encoding="utf-8")))
        break
    return entries


_OWNER = re.compile(r"^(shots|boards|knowledge[.]concepts)\[(\d+)\]")


def _allowed(spec, rule, where):
    """The text of the board a forbidden pattern may be named on, or None.

    A rule may carry ``allow: {"chapter": 历史背景, "requires": ["多项式"]}``.
    The pattern stays banned everywhere. In the one chapter it names, a shot,
    a board or a concept may use it, provided the words in ``requires`` appear
    somewhere on that same shot, board or concept. The course owner's case: the
    Weierstrass approximation theorem is a different theorem from the one this
    lesson proves, so the lesson may not name it. The history chapter may, as
    long as it says "多项式" there, which is what keeps the two theorems apart.
    """
    allow = rule.get("allow")
    if not allow:
        return None
    match = _OWNER.match(where)
    if not match:
        return None
    kind, index = match.group(1), int(match.group(2))
    if kind == "knowledge.concepts":
        node = spec.get("knowledge", {}).get("concepts", [])[index]
    else:
        node = spec[kind][index]
    chapter = node.get("chapter") or node.get("course_board", {}).get("chapter")
    if chapter != allow["chapter"]:
        return None
    return json.dumps(node, ensure_ascii=False)


def allow_words(rule):
    return rule["allow"].get("requires") or []


def terminology_check(spec, scene_dir=None):
    """Run the terminology rules against one lesson specification.

    Accepts either the parsed spec or its path, because the workflow already
    holds the path while the CLI holds the parsed document.
    """
    if isinstance(spec, (str, Path)):
        scene_dir = scene_dir or Path(spec).parent
        spec = json.loads(Path(spec).read_text(encoding="utf-8"))
    terms = spec.get("terms") or {}
    if not terms:
        # A lesson without a glossary would pass silently; that is the gap this
        # gate exists to close, so treat it as a failure of the whole course.
        return {"status": "failed", "concepts_checked": 0,
                "rules": ["registration", "naming", "forbidden", "notation", "quantifiers",
                      "english_caption", "register", "numerals", "chapter_name"],
                "problems": [{"rule": "glossary", "where": spec.get("title", "spec"),
                              "detail": "缺少 terms 术语表：每个概念都要登记中文名、英文名与记号"}]}
    entries = terms.get("entries") or []
    canonical = {entry.get("zh") for entry in entries if entry.get("zh")}
    aliases = {alias for entry in entries for alias in entry.get("aliases", [])}
    problems = []

    def fail(rule, where, detail):
        problems.append({"rule": rule, "where": where, "detail": detail})

    concepts = spec.get("knowledge", {}).get("concepts", [])
    for concept in concepts:
        name = concept.get("name", "")
        where = f"concept:{concept.get('id', name)}"
        if not concept.get("english"):
            fail("registration", where, f"「{name}」缺少英文名（english）")
        if not concept.get("notation") and not concept.get("no_notation"):
            # "no_notation" is an explicit claim that the object has no standard
            # symbol (a set, say), which reads differently from a forgotten one.
            fail("registration", where, f"「{name}」缺少记号（notation）")
        if name not in canonical and name not in aliases:
            fail("naming", where, f"「{name}」未登记为标准名或别名")

        if concept.get("space", "").startswith("ℝ") and concept.get("notation"):
            notation = concept["notation"]
            # A notation only has to avoid the forbidden form; requiring the norm
            # token everywhere would reject correct notations like k^n η(kx).
            for rule in terms.get("norm_forbidden", []):
                if re.search(rule, notation):
                    fail("notation", where, f"记号混用了 |x| 型写法：{notation}")

        if concept.get("kind") == "theorem" and concept.get("notation"):
            if not re.search(r"∀|∃|\\forall|\\exists", concept["notation"]):
                fail("quantifiers", where, "定理陈述缺少量词（∀ / ∃）")

    # Every mathematical term carries its English original in the subtitles, so a
    # viewer can map the Chinese name to the literature. Speech stays Chinese.
    captions = []
    for shot in spec.get("shots", []):
        captions.append(shot.get("caption", ""))
        captions.extend(cue.get("caption", "") for cue in shot.get("cues", []))
    caption_text = "\n".join(captions)
    # New lessons are checked by default; a legacy lesson may opt out explicitly.
    require_english = terms.get("english_in_captions", True)
    for entry in entries if require_english else []:
        english = entry.get("en", "")
        if english and english not in caption_text:
            fail("english_caption", f"term:{entry.get('zh', english)}",
                 f"字幕未标注英文原名：{entry.get('zh', '')}（{english}）")

    # Register: the words on screen read like mathematics, not like a chat.
    # Colloquial shortcuts survive every other gate because they are not wrong,
    # only unprofessional; this rule keeps them off the board.
    informal = ["四条账", "两条账", "一笔账", "拉进积分", "塞进", "好办", "证明的心脏"]
    informal += terms.get("register_forbidden", [])
    on_screen = []
    for shot in spec.get("shots", []):
        on_screen += [shot.get("headline", ""), shot.get("caption", "")]
        visual = shot.get("visual") or {}
        for field in ("rows", "carry_rows"):
            on_screen += [row for row in visual.get(field, []) if isinstance(row, str)]
    on_screen += [item for board in spec.get("boards", []) for item in board.get("items", [])]
    cards = spec.get("cards") or {}
    for part, keys in (("opening", ("question", "kicker")), ("closing", ("note",))):
        for key in keys:
            value = (cards.get(part) or {}).get(key, "")
            on_screen.append(" ".join(value) if isinstance(value, list) else value)
    for word in informal:
        for text in on_screen:
            if word in text:
                fail("register", f"screen text: {word}", f"屏幕文字用了口语说法「{word}」，请改用标准表述")

    # Numbers are written in Arabic numerals wherever a person reads them:
    # speech, captions, board text, bibliography. 1950 年, never 一九五零年.
    # (The reading of a year for the TTS is spoken_math's job, not the text's.)
    year = re.compile("[一二三四五六七八九零]{2,}年")
    for where, text in _corpus(spec, scene_dir):
        match = year.search(text)
        if match:
            fail("numerals", f"{where}:{text.count(chr(10), 0, match.start()) + 1}",
                 f"汉字数字的年份「{match.group(0)}」，请写成阿拉伯数字（如 1950 年）")

    # A chapter label is printed in the header and read by the viewer, so it
    # names the content. A production stage such as 开场 makes the lesson sound
    # generated; the opening chapter is 引子.
    stage_names = {"开场": "引子"}
    labels = {board.get("chapter", "") for board in spec.get("boards", [])}
    labels |= {shot.get("course_board", {}).get("chapter", "") for shot in spec.get("shots", [])}
    for label in sorted(labels):
        if label in stage_names:
            fail("chapter_name", f"chapter: {label}",
                 f"章节名「{label}」是制作环节名，请改用内容名称（例如「{stage_names[label]}」）")

    corpus = _corpus(spec, scene_dir)
    for rule in terms.get("forbidden", []):
        pattern, why = rule.get("pattern"), rule.get("why", "")
        for where, text in corpus:
            allowed = _allowed(spec, rule, where)
            for match in re.finditer(pattern, text):
                if allowed and all(word in allowed for word in allow_words(rule)):
                    continue  # named on a board that also says what keeps it distinct
                line = text.count("\n", 0, match.start()) + 1
                fail("forbidden", f"{where}:{line}", f"{match.group(0)} —— {why}")

    status = "passed" if not problems else "failed"
    return {"status": status, "concepts_checked": len(concepts),
            "rules": ["registration", "naming", "forbidden", "notation", "quantifiers",
                      "english_caption", "register", "numerals", "chapter_name"],
            "problems": problems}


if __name__ == "__main__":
    import sys

    spec_path = Path(sys.argv[1])
    print(json.dumps(terminology_check(json.loads(spec_path.read_text(encoding="utf-8")),
                                     scene_dir=spec_path.parent),
                     ensure_ascii=False, indent=2))
