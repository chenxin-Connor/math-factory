"""Local review workbench for built lessons.

Serves the player, the lesson timeline and a per-lesson note file, so a reviewer
can pause on a frame, circle a region, and leave a note that a later fix round
can act on. Standard library only: the pipeline already has enough dependencies.

    python code/review-studio/server.py            # http://127.0.0.1:8765
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from review_gate import review_status, video_fingerprint  # noqa: E402

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
VIDEOS = ROOT.parent.parent / "newvideo"
LESSONS = ROOT.parent.parent / "lessiondesign"
KNOWLEDGE = ROOT.parent.parent / "obsidian"

MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8", ".json": "application/json",
        ".mp4": "video/mp4", ".png": "image/png", ".svg": "image/svg+xml",
        ".wav": "audio/wav", ".ico": "image/x-icon"}


def lesson_dir(lesson_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", lesson_id):
        raise ValueError("invalid lesson id")
    path = (VIDEOS / lesson_id).resolve()
    if VIDEOS.resolve() not in path.parents:
        raise ValueError("lesson path escapes the video folder")
    return path


def lessons() -> list[dict]:
    found = []
    for path in sorted(VIDEOS.glob("*/timeline.json")):
        try:
            timeline = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        fps = timeline.get("fps", 30)
        found.append({"id": path.parent.name,
                      "seconds": round(timeline.get("frames", 0) / fps, 1),
                      "shots": len(timeline.get("shots", [])),
                      "hasVideo": (path.parent / "lesson.mp4").is_file()})
    return found


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet while reviewing
        pass

    def _send(self, body: bytes, content_type: str, status: int = 200, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # the browser dropped a range request; nothing to report

    def _json(self, payload, status=200):
        self._send(json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8", status)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        query = self.path.split("?", 1)[1] if "?" in self.path else ""
        params = dict(pair.split("=", 1) for pair in query.split("&") if "=" in pair)

        if path == "/api/lessons":
            return self._json({"lessons": lessons()})
        if path == "/api/lesson":
            folder = lesson_dir(params["id"])
            timeline = json.loads((folder / "timeline.json").read_text(encoding="utf-8"))
            notes = self._read_notes(folder)
            return self._json({"timeline": timeline, "notes": notes,
                               "video": f"/video?id={params['id']}"})
        if path == "/api/notes":
            return self._json(self._read_notes(lesson_dir(params["id"])))
        if path == "/video":
            return self._video(lesson_dir(params["id"]) / "lesson.mp4")
        if path == "/api/frame":
            return self._frame(params["id"], params.get("frame", "0"), params.get("tag", ""))
        if path == "/api/sync":
            return self._json(sync(lesson_dir(params["id"])))
        if path == "/api/cuesheet":
            return self._json(cue_sheet(lesson_dir(params["id"])))
        if path == "/api/export":
            return self._export(lesson_dir(params["id"]))
        if path == "/api/status":
            return self._json(review_status(lesson_dir(params["id"])))
        if path == "/api/source":
            return self._json(source_packet(lesson_dir(params["id"])))

        static = (STATIC / path.lstrip("/")).resolve()
        if STATIC.resolve() not in static.parents and static != STATIC:
            return self._send(b"forbidden", "text/plain", 403)
        target = static if static.is_file() else STATIC / "index.html"
        suffix = target.suffix.lower()
        return self._send(target.read_bytes(), MIME.get(suffix, "application/octet-stream"))

    def do_HEAD(self):
        self.do_GET()

    def do_PUT(self):
        path = self.path.split("?", 1)[0]
        params = dict(pair.split("=", 1) for pair in
                      (self.path.split("?", 1)[1] if "?" in self.path else "").split("&")
                      if "=" in pair)
        length = int(self.headers.get("Content-Length", 0))
        payload = self.rfile.read(length)
        if path not in ("/api/notes", "/api/signoff"):
            return self._send(b"not found", "text/plain", 404)
        try:
            data = json.loads(payload.decode("utf-8"))
        except ValueError:
            return self._send(b"invalid json", "text/plain", 400)
        folder = lesson_dir(params["id"])
        target = folder / "review.json"
        if path == "/api/signoff":
            self._signoff(folder, data)
            return
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._json({"ok": True, "path": str(target)})

    def _signoff(self, folder: Path, data: dict):
        """Record that a person reviewed this exact render. Signing is refused while
        a note is still open, so the button cannot stand in for reading the notes."""
        current = review_status(folder)
        if current["open_notes"]:
            return self._json({"ok": False, "error": f"{current['open_notes']} 条批注还没验收，先处理再签收"},
                              409)
        timeline = json.loads((folder / "timeline.json").read_text(encoding="utf-8"))
        review_path = folder / "review.json"
        record = json.loads(review_path.read_text(encoding="utf-8")) if review_path.is_file() else {}
        record["notes"] = data.get("notes", record.get("notes", []))
        record["signoff"] = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "reviewer": data.get("reviewer") or "reviewer",
            "video": video_fingerprint(folder / "lesson.mp4"),
            "frames": timeline["frames"],
            "notes": len(record["notes"]),
        }
        (folder / "review.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
        self._json({"ok": True, "signoff": record["signoff"]})

    def _frame(self, lesson_id: str, frame: str, tag: str):
        """Extract one exact frame, so a note always carries the picture it was
        written on. Cached under review-frames/ and reused by the before/after view."""
        folder = lesson_dir(lesson_id)
        target = folder / "review-frames"
        target.mkdir(exist_ok=True)
        name = f"{tag or 'frame'}-{int(frame):06d}.png"
        # An "after" picture must come from the current render. Keying its cache on
        # the video file means a rebuild can never bring back the picture captured
        # from the previous render, which would make the before/after pair lie.
        # "before" pictures stay as they were when the note was written.
        if tag and tag.startswith("after-"):
            movie = folder / "lesson.mp4"
            stamp = int(movie.stat().st_mtime) if movie.is_file() else "missing"
            name = f"{tag}-{int(frame):06d}-{stamp}.png"
        cached = target / name
        if not cached.is_file():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(folder / "lesson.mp4"),
                           "-vf", f"select=eq(n\\,{int(frame)})", "-vframes", "1",
                           str(cached)], check=True)
        return self._send(cached.read_bytes(), "image/png")

    def _read_notes(self, folder: Path) -> dict:
        target = folder / "review.json"
        if not target.is_file():
            return {"notes": []}
        return json.loads(target.read_text(encoding="utf-8"))

    def _export(self, folder: Path):
        body = export_packet(folder)
        self._send(body, "text/html; charset=utf-8",
                   extra={"Content-Disposition": f'attachment; filename="{folder.name}-review.html"'})

    def _video(self, movie: Path):
        if not movie.is_file():
            return self._send(b"not rendered yet", "text/plain", 404)
        size = movie.stat().st_size
        start, end = 0, size - 1
        header = self.headers.get("Range")
        status, extra = 200, {}
        if header and header.startswith("bytes="):
            match = re.match(r"bytes=(\d*)-(\d*)", header)
            if match:
                start = int(match.group(1) or 0)
                end = int(match.group(2)) if match.group(2) else size - 1
                end = min(end, size - 1)
                status = 206
                extra["Content-Range"] = f"bytes {start}-{end}/{size}"
        with movie.open("rb") as handle:
            handle.seek(start)
            body = handle.read(end - start + 1)
        self._send(body, "video/mp4", status, {"Accept-Ranges": "bytes", **extra})


def _pipeline_manifest(lesson_id: str) -> dict:
    """The pipeline manifest of a lesson: which spec and which knowledge base it used."""
    for path in sorted(LESSONS.glob("*.pipeline.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        target = Path(data.get("output", ""))
        if target.name == lesson_id:
            folder = path.parent
            return {"spec": (folder / data["spec"]).resolve() if data.get("spec") else None,
                    "knowledge": (folder / data["knowledge_base"]).resolve() if data.get("knowledge_base") else None,
                    "archive": (folder / data["reference"]["archive"]).resolve() if data.get("reference", {}).get("archive") else None}
    return {}


def _read_json(path: Path):
    if not path or not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def source_packet(folder: Path) -> dict:
    """The original lecture and the teaching plan, for reading before reviewing.

    A reviewer who has not read the source can only judge polish; this puts the
    source transcript (with timestamps that seek the player) next to the lesson's
    own plan — chapter division, what each board teaches, the formulas it shows
    and the source span it covers.
    """
    paths = _pipeline_manifest(folder.name)
    spec = _read_json(paths.get("spec")) or {}
    knowledge = _read_json((paths.get("knowledge") or Path("/nonexistent")) / "kb-manifest.json") or {}
    archive = paths.get("archive")
    asr = _read_json(archive / "asr.json") if archive else None
    reference = _read_json(folder / "reference.json") or {}
    segments = [
        {"start": round(item.get("start", 0), 2), "end": round(item.get("end", 0), 2),
         "text": item.get("text", "").strip()}
        for item in (asr or {}).get("segments", []) if item.get("text", "").strip()
    ]
    boards = []
    for board in spec.get("boards", []):
        boards.append({
            "id": board.get("id"), "chapter": board.get("chapter"), "layout": board.get("layout"),
            "purpose": board.get("purpose"), "items": board.get("items", []),
            "animation": board.get("animation"), "shots": board.get("shots", []),
            "source": board.get("source"),
            # The history board has no span of the source: its evidence is
            # the bibliography the lesson cites for it.
            "sources": ((spec.get("history") or {}).get("sources") or []
                        if board.get("chapter") == ((spec.get("history") or {}).get("chapter") or "历史背景") else []),
        })
    # Per-chapter concepts and formulas from the knowledge base, so the reviewer
    # can see the mathematics the lesson is supposed to state.
    concepts = [{"name": item.get("name"), "english": item.get("english"),
                 "notation": item.get("notation"), "definition": item.get("definition"),
                 "chapter": item.get("chapter"), "kind": item.get("kind")}
                for item in knowledge.get("concepts", [])]
    chapters = [{"id": item.get("id"), "label": item.get("label"), "start": item.get("start"),
                 "end": item.get("end"), "source_note": item.get("source_note")}
                for item in knowledge.get("chapters", [])]
    # The source timestamps a shot cites are what tie the original video to this
    # remake. They are the only sound way to jump from a transcript line to the
    # frame that teaches it: the two videos do not share a clock.
    timeline = _read_json(folder / "timeline.json") or {}
    spans = []
    for shot, timed in zip(spec.get("shots", []), timeline.get("shots", [])):
        cited = shot.get("source") or []
        if isinstance(cited, str):
            cited = [cited]
        for value in cited:
            try:
                spans.append((float(value), timed["startFrame"]))
            except (TypeError, ValueError):
                continue
    spans.sort()
    remap = []
    for segment in segments:
        start = segment["start"]
        # The shot that cites the latest source moment at or before this line.
        frame = next((frame for time, frame in reversed(spans) if time <= start),
                     spans[0][1] if spans else None)
        remap.append({**segment, "frame": frame})

    shots = [{"id": shot.get("id"), "headline": shot.get("headline"),
              "chapter": (shot.get("course_board") or {}).get("chapter"),
              "formulas": [row if isinstance(row, str) else row.get("tex")
                           for row in (shot.get("visual") or {}).get("rows", [])],
              "speech": shot.get("speech"), "caption": shot.get("caption"),
              "source": shot.get("source")} for shot in spec.get("shots", [])]
    return {
        "lesson": folder.name,
        "source": {"url": reference.get("source") or (asr and reference.get("source")),
                   "duration": reference.get("duration_seconds"),
                   "language": (asr or {}).get("language"),
                   "segments": remap},
        "plan": {
            "title": spec.get("title"), "topic": spec.get("topic"),
            "audience": spec.get("audience"), "prerequisites": spec.get("prerequisites", []),
            "objectives": spec.get("objectives", []), "teaching_sequence": spec.get("teaching_sequence", []),
            "source_takeaways": spec.get("source_takeaways", []),
            "boards": boards, "checks": spec.get("checks", []),
            "visual_style": spec.get("visual_style"), "fidelity": spec.get("fidelity"),
            "history": spec.get("history") or None,
        },
        "knowledge": {"chapters": chapters, "concepts": concepts},
        "shots": shots,
    }


def cue_sheet(folder: Path) -> dict:
    """Cut points and chapter boundaries for the music bed.

    A bed that ignores the cuts sounds pasted on. This is the same cue sheet a
    composer would read: every shot boundary, plus the chapters that start a new
    musical phrase, with the frame number so an accent can land exactly there.
    """
    timeline = json.loads((folder / "timeline.json").read_text(encoding="utf-8"))
    fps = timeline["fps"]
    chapters = []
    seen = set()
    for shot in timeline["shots"]:
        chapter = (shot.get("course_board") or {}).get("chapter") or shot["id"]
        if chapter in seen:
            continue
        seen.add(chapter)
        chapters.append({"chapter": chapter, "frame": shot["startFrame"],
                         "seconds": round(shot["startFrame"] / fps, 3)})
    cuts = [{"shot": shot["id"], "frame": shot["startFrame"],
             "seconds": round(shot["startFrame"] / fps, 3),
             "chapter": (shot.get("course_board") or {}).get("chapter"),
             "frames": shot["frames"]} for shot in timeline["shots"]]
    return {"fps": fps, "frames": timeline["frames"],
            "seconds": round(timeline["frames"] / fps, 3),
            "music": timeline.get("music"), "chapters": chapters, "cuts": cuts}


def export_packet(folder: Path) -> bytes:
    """One self-contained HTML file: frames, notes, timeline and cue sheet.

    Nothing to install and nothing to serve: the reviewer opens the file, and an
    Agent can read or edit it as plain text. Frames are embedded so the packet
    survives being moved away from the render folder.
    """
    timeline = json.loads((folder / "timeline.json").read_text(encoding="utf-8"))
    data = json.loads((folder / "review.json").read_text(encoding="utf-8")) if (folder / "review.json").is_file() else {"notes": []}
    frames = {}
    for note in data.get("notes", []):
        for field in ("before", "after"):
            url = note.get(field)
            if not url or url in frames:
                continue
            name = f"{note['id']}-{field}.png"
            path = folder / "review-frames" / f"{field}-{note['id']}-{int(note.get('frame') or 0):06d}.png"
            if path.is_file():
                import base64
                frames[url] = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    payload = {
        "lesson": folder.name,
        "timeline": {k: timeline[k] for k in ("fps", "frames", "music")},
        "shots": [{"id": shot["id"], "headline": shot["headline"],
                   "chapter": (shot.get("course_board") or {}).get("chapter"),
                   "startFrame": shot["startFrame"], "frames": shot["frames"],
                   "cues": [{"from": shot["startFrame"] + cue["from"], "frames": cue["frames"],
                             "caption": cue["caption"]} for cue in shot.get("voiceCues", [])]}
                  for shot in timeline["shots"]],
        "cuesheet": cue_sheet(folder),
        "source": source_packet(folder),
        "notes": data.get("notes", []),
        "conversation": data.get("conversation", []),
    }
    html = TEMPLATE.replace("__LESSON__", folder.name).replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))
    html = html.replace("__FRAMES__", json.dumps(frames, ensure_ascii=False))
    return html.encode("utf-8")


TEMPLATE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>审阅包 · __LESSON__</title>
<style>
body{margin:0;background:#f4f6f2;color:#141a16;font:14px/1.6 "Noto Sans CJK SC",sans-serif;padding:32px}
h1{font-size:20px}h2{font-size:15px;margin-top:26px;border-top:1px solid #dde2d9;padding-top:16px}
.meta{color:#5f6b62;font-size:12.5px;font-variant-numeric:tabular-nums}
.note{background:#fff;border:1px solid #dde2d9;border-left:3px solid #c8451d;border-radius:10px;padding:12px 14px;margin-bottom:12px}
.note h3{font-size:13px;margin:0 0 6px}
.note img{width:320px;border-radius:8px;border:1px solid #dde2d9;margin:6px 8px 0 0;background:#000}
pre{background:#fff;border:1px solid #dde2d9;border-radius:10px;padding:14px;overflow:auto;font-size:12px}
</style>
<h1>审阅包 · <span id="lesson"></span></h1>
<p class="meta" id="meta"></p>
<h2>批注</h2><div id="notes"></div>
<h2>对话</h2><div id="talk"></div>
<h2>配乐 cue sheet（章节与镜头切点）</h2><div id="cuesheet"></div>
<h2>原始数据（Agent 可直接读）</h2>
<pre id="raw"></pre>
<script id="payload" type="application/json">__PAYLOAD__</script>
<script id="frames" type="application/json">__FRAMES__</script>
<script>
const data = JSON.parse(document.getElementById('payload').textContent);
const frames = JSON.parse(document.getElementById('frames').textContent);
const tc = (f) => { const s = f / data.timeline.fps; return String(Math.floor(s/60)).padStart(2,'0') + ':' + String(Math.floor(s%60)).padStart(2,'0') + '.' + String(Math.floor(s*100%100)).padStart(2,'0'); };
document.getElementById('lesson').textContent = data.lesson;
document.getElementById('meta').textContent = `${(data.timeline.frames/data.timeline.fps).toFixed(1)}s · ${data.shots.length} 个镜头 · ${data.notes.length} 条批注 · ${data.timeline.fps} fps`;
const status = {todo:'待办',fixed:'已修',verified:'已验',reopened:'重开'};
document.getElementById('notes').innerHTML = data.notes.map((n) => `<div class="note"><h3>${n.id} · ${status[n.status]||n.status} · ${n.category||''} · ${n.priority||''} · ${n.frame!=null?tc(n.frame)+' (frame '+n.frame+')':''}</h3><div>${n.comment||''}</div>${n.textEdit?`<div class="meta">原文：${n.textEdit.original||''}<br>建议：${n.textEdit.suggested||''}</div>`:''}${n.region?`<div class="meta">区域 ${JSON.stringify(n.region)}</div>`:''}${n.before&&frames[n.before]?`<img src="${frames[n.before]}">`:''}${n.after&&frames[n.after]?`<img src="${frames[n.after]}">`:''}</div>`).join('');
document.getElementById('talk').innerHTML = (data.conversation||[]).map((m)=>`<p><b>${m.role==='user'?'审片人':'Agent'}</b> · ${m.time||''}<br>${m.text}</p>`).join('');
document.getElementById('cuesheet').innerHTML = data.cuesheet.chapters.map((c)=>`<p class="meta">${c.chapter} · frame ${c.frame} · ${c.seconds}s</p>`).join('');
document.getElementById('raw').textContent = JSON.stringify({notes:data.notes, cuesheet:data.cuesheet}, null, 2);
</script></html>"""


def sync(folder: Path) -> dict:
    """Detect a re-render and refresh the 'after' picture of every fixed note.

    The note keeps the frame it was written on ('before'); when the video file
    changes, the same frame is captured again from the new render so the reviewer
    can verify the fix instead of re-finding the moment.
    """
    movie = folder / "lesson.mp4"
    stat = movie.stat() if movie.is_file() else None
    fingerprint = {"mtime": int(stat.st_mtime) if stat else 0,
                   "size": stat.st_size if stat else 0}
    review = folder / "review.json"
    data = json.loads(review.read_text(encoding="utf-8")) if review.is_file() else {"notes": []}
    changed = data.get("video") != fingerprint
    # Always point a fixed note at the same frame of the current render, so the
    # before/after pair stays comparable even if the note's frame was corrected.
    for note in data.get("notes", []):
        if note.get("status") == "fixed" and note.get("frame") is not None:
            note["after"] = (f"/api/frame?id={folder.name}&frame={note['frame']}"
                             f"&tag=after-{note['id']}")
    if changed:
        data["video"] = fingerprint
    previous = json.loads(review.read_text(encoding="utf-8")) if review.is_file() else None
    if previous != data:
        review.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts = {}
    for note in data.get("notes", []):
        counts[note.get("status", "todo")] = counts.get(note.get("status", "todo"), 0) + 1
    return {"changed": changed, "video": fingerprint, "counts": counts}


def serve(port=8765, lesson=None, open_browser=True):
    """Run the workbench; ``lesson`` is the id to preselect in the picker."""
    import webbrowser

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}" + (f"/?lesson={lesson}" if lesson else "")
    print(f"review studio: {url}", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    lesson = sys.argv[2] if len(sys.argv) > 2 else None
    serve(port, lesson)


if __name__ == "__main__":
    main()
