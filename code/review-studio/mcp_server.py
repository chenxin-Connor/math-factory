"""MCP surface for the review workbench (stdio, JSON-RPC 2.0).

The reviewer circles a region or types a request in the browser; an Agent reads the
same review.json through these tools, fixes the lesson, and answers here. Nothing
is stored outside the lesson folder, so the loop survives a restart.

Register it with any MCP client, for example:

    {"mcpServers": {"review-studio": {
        "command": "/path/math-factory/.conda-env/bin/python",
        "args": ["/path/math-factory/code/review-studio/mcp_server.py"]}}}
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from server import cue_sheet, lesson_dir, lessons, source_packet  # noqa: E402
from review_gate import review_status  # noqa: E402


def _read(folder: Path) -> dict:
    path = folder / "review.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"notes": []}


def _write(folder: Path, data: dict) -> dict:
    (folder / "review.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def _timeline(folder: Path) -> dict:
    return json.loads((folder / "timeline.json").read_text(encoding="utf-8"))


def _pack(note: dict, timeline: dict) -> dict:
    """Resolve a note to the exact picture and words it refers to."""
    frame = note.get("frame")
    shot = next((item for item in timeline["shots"]
                 if frame is not None and item["startFrame"] <= frame < item["startFrame"] + item["frames"]), None)
    return {**note, "shot": shot and {"id": shot["id"], "headline": shot["headline"],
                                      "chapter": (shot.get("course_board") or {}).get("chapter")}}


def tools() -> list[dict]:
    lesson = {"type": "string", "description": "Lesson id, for example lesson-02"}
    note_id = {"type": "string", "description": "Note id from the review file"}
    return [
        {"name": "list_lessons", "description": "Lessens available for review with duration, shots and open notes.",
         "inputSchema": {"type": "object", "properties": {}}},
        {"name": "read_timeline", "description": "Shot list, per-shot narration cues and frame numbers of one lesson.",
         "inputSchema": {"type": "object", "required": ["lesson"], "properties": {"lesson": lesson}}},
        {"name": "list_notes", "description": "Review notes, optionally filtered by status (todo/fixed/verified/reopened).",
         "inputSchema": {"type": "object", "required": ["lesson"], "properties": {
             "lesson": lesson, "status": {"type": "string"}}}},
        {"name": "add_note", "description": "Add a review note pinned to a frame, a time range or a circled region.",
         "inputSchema": {"type": "object", "required": ["lesson", "comment"], "properties": {
             "lesson": lesson, "comment": {"type": "string"},
             "kind": {"type": "string", "enum": ["frame", "range", "region", "text"]},
             "frame": {"type": "integer"}, "range": {"type": "array", "items": {"type": "integer"}},
             "region": {"type": "object"}, "category": {"type": "string"},
             "priority": {"type": "string", "enum": ["P0", "P1", "P2"]}}}},
        {"name": "update_note", "description": "Change a note: mark it fixed/verified, edit the comment or the suggested copy.",
         "inputSchema": {"type": "object", "required": ["lesson", "id"], "properties": {
             "lesson": lesson, "id": note_id, "status": {"type": "string"},
             "comment": {"type": "string"}, "suggested": {"type": "string"}}}},
        {"name": "read_conversation", "description": "Reviewer requests and Agent replies recorded in the workbench.",
         "inputSchema": {"type": "object", "required": ["lesson"], "properties": {"lesson": lesson}}},
        {"name": "say", "description": "Post an Agent reply into the workbench conversation.",
         "inputSchema": {"type": "object", "required": ["lesson", "text"], "properties": {
             "lesson": lesson, "text": {"type": "string"}}}},
        {"name": "review_status",
         "description": "Open notes, sign-off and whether this render may ship. Signing is done by the person in the browser.",
         "inputSchema": {"type": "object", "required": ["lesson"], "properties": {"lesson": lesson}}},
        {"name": "read_cuesheet", "description": "Chapter starts and shot cut points, used to place music accents.",
         "inputSchema": {"type": "object", "required": ["lesson"], "properties": {"lesson": lesson}}},
        {"name": "read_source", "description": "The original lecture transcript with timestamps and the lesson's teaching plan: "
         "chapter division, what each board teaches, its formulas and the shots that cover it. Read this before judging "
         "whether the lesson keeps the source's content and order.",
         "inputSchema": {"type": "object", "required": ["lesson"], "properties": {"lesson": lesson}}},
    ]


def call(name: str, args: dict):
    if name == "list_lessons":
        items = []
        for item in lessons():
            folder = lesson_dir(item["id"])
            notes = _read(folder).get("notes", [])
            items.append({**item, "open_notes": sum(1 for note in notes if note.get("status") != "verified")})
        return {"lessons": items}
    folder = lesson_dir(args["lesson"])
    if name == "read_timeline":
        timeline = _timeline(folder)
        return {"fps": timeline["fps"], "frames": timeline["frames"],
                "shots": [{"id": shot["id"], "headline": shot["headline"],
                           "chapter": (shot.get("course_board") or {}).get("chapter"),
                           "startFrame": shot["startFrame"], "frames": shot["frames"],
                           "cues": [{"frame": shot["startFrame"] + cue["from"], "frames": cue["frames"],
                                     "caption": cue["caption"]} for cue in shot.get("voiceCues", [])]}
                          for shot in timeline["shots"]]}
    if name == "list_notes":
        timeline = _timeline(folder)
        notes = [_pack(note, timeline) for note in _read(folder).get("notes", [])]
        if args.get("status"):
            notes = [note for note in notes if note.get("status") == args["status"]]
        return {"notes": notes}
    if name == "add_note":
        data = _read(folder)
        note = {"id": f"n{int(time.time() * 1000):x}", "kind": args.get("kind", "frame"),
                "frame": args.get("frame"), "range": args.get("range"), "region": args.get("region"),
                "category": args.get("category", "画面"), "priority": args.get("priority", "P1"),
                "status": "todo", "comment": args["comment"],
                "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
        data.setdefault("notes", []).append(note)
        _write(folder, data)
        return {"note": _pack(note, _timeline(folder))}
    if name == "update_note":
        data = _read(folder)
        note = next((item for item in data.get("notes", []) if item["id"] == args["id"]), None)
        if note is None:
            raise ValueError(f"no note {args['id']}")
        for field in ("status", "comment"):
            if field in args:
                note[field] = args[field]
        if "suggested" in args:
            note.setdefault("textEdit", {})["suggested"] = args["suggested"]
        _write(folder, data)
        return {"note": note}
    if name == "read_conversation":
        return {"conversation": _read(folder).get("conversation", [])}
    if name == "say":
        data = _read(folder)
        data.setdefault("conversation", []).append(
            {"role": "agent", "text": args["text"], "time": time.strftime("%H:%M:%S")})
        _write(folder, data)
        return {"ok": True}
    if name == "review_status":
        return review_status(folder)
    if name == "read_cuesheet":
        return cue_sheet(folder)
    if name == "read_source":
        return source_packet(folder)
    raise ValueError(f"unknown tool {name}")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            continue
        method = request.get("method")
        request_id = request.get("id")
        if method == "initialize":
            reply = {"jsonrpc": "2.0", "id": request_id, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "review-studio", "version": "1.0"}}}
        elif method == "tools/list":
            reply = {"jsonrpc": "2.0", "id": request_id, "result": {"tools": tools()}}
        elif method == "tools/call":
            try:
                result = call(request["params"]["name"], request["params"].get("arguments", {}))
                reply = {"jsonrpc": "2.0", "id": request_id,
                         "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}}
            except Exception as error:
                reply = {"jsonrpc": "2.0", "id": request_id, "isError": True,
                         "result": {"content": [{"type": "text", "text": f"{type(error).__name__}: {error}"}]}}
        elif request_id is None:
            continue  # a notification, nothing to answer
        else:
            reply = {"jsonrpc": "2.0", "id": request_id,
                     "error": {"code": -32601, "message": f"unsupported method {method}"}}
        sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
