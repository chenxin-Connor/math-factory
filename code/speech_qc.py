"""Does the narration sound like a teacher, and can the TTS read it?

Two failures that no other gate sees, both reported per shot:

``repeat``    A cue ends by restating what it just said. This is the single
              clearest sign of generated narration: a sentence, then the same
              sentence in other words, put there to fill the length target.
              The check compares every pair of sentences in a cue by character
              bigram overlap; a pair above REPEAT_SIMILARITY is a repeat.
``register``  Announcer phrasing: 换句话说 / 首先其次因此 ladders / 这正是 / 值得注意的是,
              and filler openers that say nothing (那么, 好, 所以说 at the start).
``spoken``    Notation the TTS rewrite does not know (see ``spoken_math``). The
              TTS would guess at it and read a different formula from the one
              on screen.

Run on a spec:  python code/speech_qc.py lessiondesign/lesson-02.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from spoken_math import speech_check, spoken

REPEAT_CONTAINMENT = 0.80   # most of a clause appears again inside another one
REPEAT_PREFIX = 10          # or two clauses open with the same ten characters…
REPEAT_PREFIX_SCORE = 0.35  # …and share enough that it is the same statement
MIN_CLAUSE = 6              # a shorter clause shares bigrams by chance

_SENTENCE = re.compile(r"[^。！？!?；;]+[。！？!?；;]?")
# A connective that announces structure instead of carrying meaning.
ANNOUNCER = [
    "换句话说", "值得注意的是", "需要注意的是", "不难发现", "显而易见", "毋庸置疑",
    "综上所述", "总而言之", "换言之", "毫无疑问", "众所周知", "毫无疑问地",
    "这就是我们常说的", "这就是我们要说的", "这正是我们要说明的", "这正是我们",
    "这恰恰说明", "在这个意义上", "从某种意义上说", "一方面.*另一方面",
]
# A ladder: two or more of these in one cue, in the 首先/其次/最后 family.
LADDER = re.compile(r"首先|其次|再次|最后|第一|第二|第三|接着|然后|此外|另外")
# A connective that continues the clause before it rather than restating it.
CONNECTIVE = re.compile(r"^(因为|由于|所以|但是|但|而|并且|而且|也就是|即|就是|于是|从而|那么|这样|这时|其中|也就是说|换句话说)[，,]?")
# A filler opener: the sentence starts with a word that carries no content.
FILLER_OPEN = re.compile(r"^(那么|好[，, ]|所以说|那么现在|好的[，, ]|嗯[，, ]|那我们|这里我们)[，, ]?")
# A claim about the argument's importance instead of the argument.
EMPHASIS = ["这一点很关键", "这一步是整个证明的关键", "关键就在这里", "这一点非常重要", "这是最核心的"]


def _clauses(text: str) -> list[str]:
    """Split a cue into clauses: comma-level units, which is where repeats live.

    A generated narration repeats itself at clause level — "之所以需要这个形式，
    是因为接下来处理卷积。之所以需要这个形式，是因为卷积里出现的正是…" —
    while the rest of the sentence keeps changing, so whole-sentence comparison
    misses it. Commas and full stops both end a clause.
    """
    parts = re.split(r"[，,。！？!?；;：:]", text)
    return [part.strip() for part in parts if len(part.strip()) >= MIN_CLAUSE]


def _grams(text: str, size: int = 2) -> set[str]:
    compact = re.sub(r"[\s\"'“”‘’（）()「」]", "", text)
    return {compact[index:index + size] for index in range(len(compact) - size + 1)}


def _containment(first: str, second: str) -> float:
    """How much of the shorter clause is inside the other one.

    Containment, not Jaccard: a restatement usually adds or drops a tail, and a
    symmetric measure punishes that. Here the shorter clause is the claim, and
    the question is how much of it the other one repeats.
    """
    a, b = _grams(first), _grams(second)
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def _common_prefix(first: str, second: str) -> int:
    compact = lambda value: re.sub(r"\s", "", value)
    a, b = compact(first), compact(second)
    count = 0
    for left, right in zip(a, b):
        if left != right:
            break
        count += 1
    return count


def repeats(text: str) -> list[dict]:
    """Clauses that repeat an earlier clause of the same cue."""
    clauses = _clauses(text)
    found = []
    for index, clause in enumerate(clauses):
        for back in range(max(0, index - 4), index):
            earlier = clauses[back]
            # "范数小于一时，因为范数小于一时…" is one sentence continuing across a
            # comma, not a repeat: the second clause opens with a connective that
            # needs the first one. Only a non-adjacent pair, or an adjacent pair
            # without such a connective, can be a restatement.
            if back == index - 1 and CONNECTIVE.match(clause):
                continue
            score = _containment(earlier, clause)
            prefix = _common_prefix(earlier, clause)
            repeated = (score >= REPEAT_CONTAINMENT
                        or (prefix >= REPEAT_PREFIX and score >= REPEAT_PREFIX_SCORE))
            if repeated:
                found.append({"first": earlier, "second": clause,
                              "score": round(max(score, prefix / max(len(earlier), 1)), 2),
                              "kind": "restatement" if score >= REPEAT_CONTAINMENT else "same-opening"})
    return found


def register_problems(text: str) -> list[tuple[str, str]]:
    """Announcer phrasing, fillers and ladders in one cue."""
    found = []
    for pattern in ANNOUNCER:
        match = re.search(pattern, text)
        if match:
            found.append(("announcer", match.group(0)))
    sentences = [item for item in re.split(r"[。！？!?；;]", text) if item.strip()]
    for sentence in sentences:
        match = FILLER_OPEN.match(sentence.strip())
        if match:
            found.append(("filler", match.group(0).strip("，, ")))
    for phrase in EMPHASIS:
        if phrase in text:
            found.append(("emphasis", phrase))
    if len(set(LADDER.findall(text))) >= 3:
        found.append(("ladder", "、".join(dict.fromkeys(LADDER.findall(text)))))
    return found


def speech_check_spec(lesson: dict) -> dict:
    """Run every speech rule over every cue of a lesson."""
    problems = []
    overrides = lesson.get("spoken") or {}
    cues = 0
    for shot in lesson.get("shots", []):
        parts = shot.get("cues") or [shot]
        for index, cue in enumerate(parts):
            cues += 1
            where = f"{shot['id']}:{index}" if len(parts) > 1 else shot["id"]
            text = cue["speech"]
            for item in repeats(text):
                problems.append({
                    "rule": "repeat", "where": where, **item,
                    "detail": f"和前面重复（{item['score']:.2f}）：「{item['second'][:40]}」"})
            for kind, phrase in register_problems(text):
                problems.append({
                    "rule": "register", "where": where, "detail": f"{'播音腔' if kind != 'filler' else '口头填充'}「{phrase}」",
                    "kind": kind, "phrase": phrase})
            unread = speech_check(text, overrides)
            if unread:
                problems.append({
                    "rule": "spoken", "where": where,
                    "detail": "TTS 不知道怎么读：" + "、".join(f"「{item}」" for item in unread)})
    # A lesson-wide gloss: which terms appear with their English name in captions.
    return {"status": "passed" if not problems else "failed",
            "cues_checked": cues,
            "rules": ["repeat", "register", "spoken"],
            "problems": problems,
            "spoken": {shot["id"]: [spoken(cue["speech"], overrides) for cue in (shot.get("cues") or [shot])]
                       for shot in lesson.get("shots", [])}}


if __name__ == "__main__":
    path = Path(sys.argv[1])
    report = speech_check_spec(json.loads(path.read_text(encoding="utf-8")))
    shown = {key: value for key, value in report.items() if key != "spoken"}
    print(json.dumps(shown, ensure_ascii=False, indent=2))
    for shot_id, lines in report["spoken"].items():
        if shot_id in {item["where"].split(":")[0] for item in report["problems"]}:
            for line in lines:
                print(f"[{shot_id}] {line}")
    sys.exit(0 if report["status"] == "passed" else 1)
