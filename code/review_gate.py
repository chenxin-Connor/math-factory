"""The human gate: nothing ships on automated checks alone.

Automated gates cannot judge whether a proof explanation is convincing or whether
a joke lands. So a finished lesson is signed off by a person in the review
workbench, and the sign-off is bound to the exact render it judged. A rebuild
invalidates it, an unverified note blocks it, and `--stage ship` refuses to pass.

    review.json
    {
      "notes": [...],
      "signoff": {"at": "...", "video": {"mtime": ..., "size": ...}}
    }
"""
from __future__ import annotations

import json
from pathlib import Path


def video_fingerprint(movie: Path) -> dict:
    stat = movie.stat() if movie.is_file() else None
    return {"mtime": int(stat.st_mtime) if stat else 0, "size": stat.st_size if stat else 0}


def review_status(folder: Path) -> dict:
    """Read the review record of one built lesson and say whether it may ship."""
    folder = Path(folder)
    path = folder / "review.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    notes = data.get("notes", [])
    counts = {}
    for note in notes:
        counts[note.get("status", "todo")] = counts.get(note.get("status", "todo"), 0) + 1
    open_notes = sum(count for status, count in counts.items() if status != "verified")
    signoff = data.get("signoff")
    fingerprint = video_fingerprint(folder / "lesson.mp4")
    problems = []
    if not path.is_file():
        problems.append("no review record: open the workbench (--stage review) and review the lesson")
    if open_notes:
        problems.append(f"{open_notes} note(s) are not verified: resolve them or mark them verified")
    if not signoff:
        problems.append("the reviewer has not signed the lesson off in the workbench")
    elif signoff.get("video") != fingerprint:
        problems.append("the sign-off belongs to an earlier render: review the current render again")
    return {
        "review_file": str(path) if path.is_file() else None,
        "notes": len(notes),
        "open_notes": open_notes,
        "counts": counts,
        "signoff": signoff,
        "current_video": signoff is not None and signoff.get("video") == fingerprint,
        "ok": not problems,
        "problems": problems,
    }
