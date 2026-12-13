"""Build reusable, narration-timed course lessons.

    python code/pipeline.py scaffold lesson-03 --title "…" --url https://…
    python code/pipeline.py course lessiondesign/lesson-03.pipeline.json --stage build

Standing rules live in code/defaults.py; the review gate in code/review_gate.py.
"""
import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from array import array
from fractions import Fraction
from pathlib import Path
from urllib.parse import urlparse

from defaults import TTS as DEFAULT_TTS
from board_plan import check_boards
from spoken_math import spoken
from music import apply_cue_accents, compose_ambient
from plate_export import encode_lesson

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "code"
FIXTURES = CODE / "fixtures"
FPS, WIDTH, HEIGHT = 30, 1280, 720
ID = re.compile(r"[a-z][a-z0-9_-]*\Z")
_TTS_MODELS = {}
def _tool_path():
    """Put the active interpreter's bin first so LaTeX tools resolve without activation."""
    folders = [os.environ.get("PATH", "").split(os.pathsep)]
    own = os.path.dirname(sys.executable)
    if own and own not in folders[0]:
        folders.insert(0, [own])
    return os.pathsep.join(dict.fromkeys(folder for group in folders for folder in group if folder))


def run(*args, **kwargs):
    kwargs["env"] = {**os.environ, **(kwargs.get("env") or {}), "PATH": _tool_path()}
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def probe(path):
    return json.loads(run(
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json",
        path, capture_output=True, text=True,
    ).stdout)


def record_source(destination, *, media=None, url=None, transcript=None, model=None,
                  asr_backend="faster-whisper", asr_language=None, asr_profile=None,
                  asr_initial_prompt=None, asr_device=None, asr_compute_type=None,
                  forced_aligner=None, subtitle_languages="en,en-orig,en-GB"):
    if destination.exists():
        raise FileExistsError(f"Source archive already exists: {destination}")
    if url:
        host = urlparse(url).hostname
        if urlparse(url).scheme != "https" or host not in {
            "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"
        }:
            raise ValueError("Pass an HTTPS YouTube video URL.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        stage = Path(stage)
        if media:
            media = media.resolve(strict=True)
            source = stage / ("source" + media.suffix)
            shutil.copyfile(media, source)
        else:
            result = run(
                "yt-dlp", "--no-playlist", "--no-simulate", "--no-progress",
                "--write-info-json", "--write-subs", "--write-auto-subs",
                "--sub-langs", subtitle_languages, "--sub-format", "vtt",
                "--format", "bv*+ba/b", "--merge-output-format", "mp4",
                "--print", "after_move:filepath", "-o", stage / "source.%(ext)s", url,
                capture_output=True, text=True,
            )
            if result.stderr:
                print(result.stderr, file=sys.stderr, end="")
            paths = result.stdout.splitlines()
            if len(paths) != 1:
                raise ValueError("Expected exactly one downloaded video.")
            source = Path(paths[0]).resolve(strict=True)
            if source.parent != stage.resolve():
                raise ValueError("Downloaded video is outside the source directory.")
        media_info = probe(source)
        if not any(stream["codec_type"] == "audio" for stream in media_info["streams"]):
            raise ValueError("The source needs an audio track.")
        if transcript:
            shutil.copyfile(transcript, stage / ("transcript" + transcript.suffix))
        run("ffmpeg", "-v", "error", "-i", source, "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", "pcm_s16le", stage / "audio.wav")
        if model:
            command = [sys.executable, ROOT / "asr/transcribe.py", stage / "audio.wav",
                       "--backend", asr_backend, "--model", model,
                       "--word-timestamps", "--out-prefix", stage / "asr"]
            if asr_language:
                command += ["--language", asr_language]
            if asr_profile:
                command += ["--profile", asr_profile]
            if asr_initial_prompt:
                command += ["--initial-prompt", asr_initial_prompt]
            if asr_device:
                command += ["--device", asr_device]
            if asr_compute_type:
                command += ["--compute-type", asr_compute_type]
            if forced_aligner:
                command += ["--forced-aligner", forced_aligner]
            run(*command)
        write_json(stage / "source.json", {
            "source": url or str(media),
            "media": source.name,
            "duration_seconds": float(media_info["format"]["duration"]),
            "transcripts": sorted(file.name for file in stage.iterdir()
                                  if file.name.startswith(("transcript", "asr.")) or file.suffix == ".vtt"),
        })
        destination.mkdir()
        try:
            for file in stage.iterdir():
                if file.name != "source.json":
                    file.replace(destination / file.name)
            (stage / "source.json").replace(destination / "source.json")
        except BaseException:
            shutil.rmtree(destination)
            raise
    print(destination)


def required_text(obj, field):
    value = obj[field]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be nonempty text.")
    return value


def validate(lesson, folder=None):
    for field in ("title", "audience"):
        required_text(lesson, field)
    cards = lesson.get("cards", {})
    if not isinstance(cards, dict):
        raise ValueError("cards must be an object with opening, closing and series.")
    for name, value in card_shots_texts(cards).items():
        lines = value if isinstance(value, list) else [value]
        if not all(isinstance(line, str) for line in lines):
            raise ValueError(f"cards.{name} must be text, or a list of lines of text.")
        if isinstance(value, list) and not value:
            raise ValueError(f"cards.{name} is an empty list; write its line or remove it.")
    for field in ("prerequisites", "objectives", "source_takeaways", "teaching_sequence"):
        entries = lesson[field]
        if not isinstance(entries, list) or (not entries and field != "prerequisites"):
            raise ValueError(f"{field} must be a list of text entries.")
        for entry in entries:
            required_text({field: entry}, field)
    for field in ("checks", "shots"):
        if not isinstance(lesson[field], list) or not lesson[field]:
            raise ValueError(f"{field} must be a nonempty list.")
    if not isinstance(lesson.get("boards"), list) or not lesson["boards"]:
        raise ValueError("boards must be a nonempty list: plan the boards before writing the shots.")
    lesson = {**lesson, "_folder": folder}
    board_problems = check_boards(lesson)
    if board_problems:
        raise ValueError("Board plan is incomplete: " + " ".join(board_problems[:3]))
    for check in lesson["checks"]:
        for field in ("question", "answer"):
            required_text(check, field)
    used = set()
    previous_board = None
    previous_chapter = None
    for shot in lesson["shots"]:
        for field in ("id", "headline", "speech", "caption"):
            required_text(shot, field)
        name = shot["id"]
        if not ID.fullmatch(name) or name in used:
            raise ValueError(f"Invalid or repeated shot id: {name}")
        used.add(name)
        if "cues" in shot:
            if not isinstance(shot["cues"], list) or not shot["cues"]:
                raise ValueError(f"{name}: cues must be a nonempty list.")
            for cue in shot["cues"]:
                required_text(cue, "speech")
                required_text(cue, "caption")
            if "".join(cue["speech"] for cue in shot["cues"]) != shot["speech"]:
                raise ValueError(f"{name}: TTS cues do not reproduce the narration.")
        pause = shot.get("pause_ms", 0)
        if type(pause) is not int or not 0 <= pause <= 60_000:
            raise ValueError(f"{name}: pause_ms must be an integer from 0 to 60000.")
        visual = shot.get("visual")
        if isinstance(visual, dict):
            for field in ("rows", "carry_rows"):
                for position, row in enumerate(visual.get(field) or []):
                    label = f"{name}.{field}[{position}]"
                    if isinstance(row, str):
                        # A proof step told in prose ("球内：函数值的差小于 ε，所以积分 ≤ ε")
                        # describes the mathematics instead of showing it. Such a row
                        # belongs in `speech`; the board carries the formula.
                        if field == "rows" and row.startswith("text:") and re.search(
                                r"[≤≥<>=→∈∑∫]|所以|因此|小于|大于|等于|趋于|不超过", row[5:]):
                            raise ValueError(
                                f"{label}: a text row that states mathematics ({row[5:38]}…). "
                                "Write the formula in LaTeX and keep the explanation in `speech`; "
                                "the board shows the mathematics, it does not describe it.")
                        continue
                    if not isinstance(row, dict) or not isinstance(row.get("tex"), str) or not row["tex"].strip():
                        raise ValueError(f"{label}: a row is a LaTeX string or {{\"tex\": …, \"focus\": […]}}.")
                    if field == "carry_rows" and row.get("focus"):
                        # Carried rows are already written; nothing is narrated over them.
                        raise ValueError(f"{label}: focus belongs on a row this shot writes, not on a carried row.")
                    for entry in row.get("focus") or []:
                        at = entry.get("at") if isinstance(entry, dict) else None
                        part = entry.get("part") if isinstance(entry, dict) else None
                        if not isinstance(at, (int, float)) or not 0 <= at <= 1:
                            raise ValueError(f"{label}.focus.at: a fraction of the row's narration, 0 to 1.")
                        if not isinstance(part, str) or not part or part not in row["tex"]:
                            raise ValueError(f"{label}.focus.part: must be a substring of the row's own tex.")
                        # Manim isolates the focus substrings before LaTeX is compiled,
                        # so a part that begins or ends on a spacing command (\, \; \!)
                        # does not line up with a rendered submobject and the scene fails
                        # deep inside the render. Catch it here, where it is still cheap.
                        # A trailing group brace (\int_{\mathbb{R}^n}) is fine: it closes a
                        # subscript that Manim keeps as one part.
                        stripped = part.strip()
                        # re.search, not re.match: match anchors at the start, so the
                        # "ends on a spacing command" branch could never fire.
                        if re.search(r"^\\[,;!]|\\[,;!]$", stripped) or stripped.startswith("{"):
                            raise ValueError(
                                f"{label}.focus.part: {part!r} begins or ends on a spacing "
                                "command; Manim cannot isolate it. End the part on a symbol, "
                                r"e.g. '\varepsilon \int_{B_{\delta/2}(0)}'.")
        chapter = (shot.get("course_board") or {}).get("chapter")
        if chapter != previous_chapter:
            previous_board = None   # a new chapter starts from an empty board
        previous_chapter = chapter
        # A scrolling board continues from shot to shot: what a shot carries must be
        # exactly what the previous shot left on the board. A stale carry chain makes
        # the board jump at the cut, which is the defect the scroll board exists to fix.
        if isinstance(visual, dict) and (visual.get("rows") or visual.get("carry_rows")):
            board_rows = [row["tex"] if isinstance(row, dict) else row
                          for row in (visual.get("carry_rows") or []) + (visual.get("rows") or [])]
            if previous_board is not None and (visual.get("carry_rows") or previous_board):
                carried = [row["tex"] if isinstance(row, dict) else row
                           for row in visual.get("carry_rows") or []]
                if carried != previous_board:
                    raise ValueError(
                        f"{name}: carry_rows do not continue the previous shot's board "
                        f"({len(carried)} carried, {len(previous_board)} expected). "
                        "Rebuild the carry chain: each shot carries exactly what the "
                        "previous one wrote.")
            previous_board = board_rows
        if shot["renderer"] == "manim":
            if shot.get("manim_scene"):
                required_text(shot, "manim_module")
                if not re.fullmatch(r"[A-Za-z_]\w*", shot["manim_scene"]):
                    raise ValueError(f"{name}: invalid Manim scene class name.")
            else:
                count = shot["visual"]["count"]
                if type(count) is not int or not 1 <= count <= 12:
                    raise ValueError(f"{name}: the default visual supports 1–12 dots.")
        elif shot["renderer"] != "remotion":
            raise ValueError(f"{name}: renderer must be remotion or manim.")
    # The header shows one progress segment per chapter, so the number a shot
    # declares must be the number of chapters the lesson really has, and its
    # position must be that chapter's place in the lesson.
    chapters = []
    for shot in lesson["shots"]:
        board = shot.get("course_board") or {}
        chapter = board.get("chapter")
        if chapter and chapter not in chapters:
            chapters.append(chapter)
    for shot in lesson["shots"]:
        board = shot.get("course_board") or {}
        if not board.get("chapter"):
            continue
        label = f"{shot['id']}: course_board"
        if board.get("total") != len(chapters):
            raise ValueError(f"{label}.total is {board.get('total')}, but the lesson has "
                             f"{len(chapters)} chapters ({' / '.join(chapters)}).")
        if board.get("part") != chapters.index(board["chapter"]) + 1:
            raise ValueError(f"{label}.part is {board.get('part')}, but {board['chapter']} is chapter "
                             f"{chapters.index(board['chapter']) + 1} of the lesson.")
    legacy = scene_source_problems(lesson)
    if legacy:
        raise ValueError("Scene source breaks the type system: " + " ".join(legacy[:4]))


# Lessons written before the type system was enforced are known debt; a lesson
# built from the current template must be clean. Add nothing to this list.
LEGACY_SCENE_LITERALS = {"lesson-01", "lesson-01-v2"}
SCENE_LITERALS = (
    (re.compile(r"font_size\s*=\s*\d"), "a numeric font size"),
    (re.compile(r"(?<![\w])size\s*=\s*\d"), "a numeric size"),
    (re.compile(r"[\"']#[0-9a-fA-F]{6}[\"']"), "a colour literal"),
)


def scene_source_problems(lesson):
    """Numeric sizes and colour literals in a lesson's scene file.

    Size and colour belong to a role in ``code/manim/tokens.py``. A scene that
    writes ``font_size=34`` or ``"#ff0000`` has left the type system, and the
    next lesson copies it. The rule was on the books while lesson two carried
    nine literals, so it is a gate now.
    """
    folder = lesson.get("_folder")
    if folder and folder.name in LEGACY_SCENE_LITERALS:
        return []
    modules = {shot.get("manim_module") for shot in lesson["shots"] if shot.get("manim_module")}
    problems = []
    paths = [((folder / module).resolve() if folder else None, module) for module in sorted(modules)]
    # The title cards are shared by every lesson; they obey the same rule.
    paths.append((CODE / "manim" / "cards.py", "cards.py"))
    for path, module in paths:
        if path is None or not path.is_file():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for pattern, what in SCENE_LITERALS:
                if pattern.search(line):
                    problems.append(f"{module}:{number}: {what} ({line.strip()[:60]})")
    return problems


def card_shots_texts(cards):
    """Every text a lesson's cards can carry, as {where: text}."""
    opening, closing = cards.get("opening") or {}, cards.get("closing") or {}
    if not isinstance(opening, dict) or not isinstance(closing, dict):
        raise ValueError("cards.opening and cards.closing must be objects.")
    return {"series": cards.get("series", ""), "opening.question": opening.get("question", ""),
            "opening.kicker": opening.get("kicker", ""), "closing.note": closing.get("note", "")}


def card_lines(value):
    """The text a card shows as a list of lines (one string counts as one line)."""
    if isinstance(value, list):
        return list(value)
    return [value] if value else []


def cache_key(*values):
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:24]


def say(text, voice, rate, target, *, backend="system", model=None, speaker="dylan",
        language="Chinese", instruct="", device=None, spoken_overrides=None):
    """Synthesize one narration cue.

    The TTS never sees raw notation: ``spoken()`` turns ``δ_k(y)`` into
    "德尔塔 下标 k 括号 y 括号" first, because a TTS handed the raw characters
    guesses at them and reads a different formula from the one on screen.
    """
    if target.is_file():
        return
    text = spoken(text, spoken_overrides)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        tmp = Path(tmp)
        (tmp / "speech.txt").write_text(text, encoding="utf-8")
        if backend == "qwen3":
            import soundfile as sf
            import torch
            from qwen_tts import Qwen3TTSModel

            target_model = model or "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
            target_device = device or ("cuda:0" if torch.cuda.is_available() else "cpu")
            if target_device.startswith("cuda") and not torch.cuda.is_available():
                raise RuntimeError("Qwen3 TTS requested CUDA, but PyTorch cannot initialize the GPU driver.")
            dtype = torch.float16 if target_device.startswith("cuda") else torch.float32
            cache_key = (target_model, target_device, str(dtype))
            tts = _TTS_MODELS.get(cache_key)
            if tts is None:
                tts = Qwen3TTSModel.from_pretrained(target_model, device_map=target_device, dtype=dtype)
                _TTS_MODELS[cache_key] = tts
            kwargs = {"text": text, "language": language, "speaker": speaker}
            if instruct:
                kwargs["instruct"] = instruct
            wavs, sample_rate = tts.generate_custom_voice(**kwargs)
            sf.write(tmp / "voice.wav", wavs[0], sample_rate)
            run("ffmpeg", "-v", "error", "-i", tmp / "voice.wav", "-ac", "1", "-ar", "48000",
                "-c:a", "pcm_s16le", tmp / "voice-48k.wav")
            (tmp / "voice-48k.wav").replace(tmp / "voice.wav")
        else:
            run("say", "-v", voice, "-r", rate, "-f", tmp / "speech.txt", "-o", tmp / "voice.aiff")
            run("ffmpeg", "-v", "error", "-i", tmp / "voice.aiff", "-ac", "1", "-ar", "48000",
                "-c:a", "pcm_s16le", tmp / "voice.wav")
        (tmp / "voice.wav").replace(target)


def ceiling(numerator, denominator):
    return (numerator + denominator - 1) // denominator


def timestamp(frame):
    ms = round(frame * 1000 / FPS)
    seconds, ms = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"


def render_manim(shot, spec, assets):
    path = CODE / "manim/lesson.py"
    if shot.get("manim_shared"):
        path = CODE / "manim" / shot["manim_shared"]
    if shot.get("manim_module"):
        path = (spec.parent / shot["manim_module"]).resolve()
    scene = shot.get("manim_scene", "GroupedObjects")
    # The cache key must follow every file the scene can execute: a lesson scene
    # imports shared modules (the scroll board), so hashing only the lesson file
    # would reuse stale clips after a shared-module fix.
    sources = [path.read_text(encoding="utf-8")]
    for extra in sorted(path.parent.glob("*.py")) + sorted((CODE / "manim").glob("*.py")):
        if extra != path:
            sources.append(extra.name + "\n" + extra.read_text(encoding="utf-8"))
    key = cache_key(shot, str(path), sources)
    target = assets / f"manim-{key}.mp4"
    if target.is_file():
        return target.name
    with tempfile.TemporaryDirectory(dir=assets.parent) as tmp:
        tmp = Path(tmp)
        config = tmp / "shot.json"
        write_json(config, shot)
        run(
            sys.executable, "-m", "manim", "--format", "mp4", "--disable_caching",
            "--resolution", f"{WIDTH},{HEIGHT}", "--fps", FPS, "--media_dir", tmp,
            "-o", "scene", path, scene,
            cwd=path.parent, env={**os.environ, "LESSON_SHOT": str(config)},
        )
        clip, = tmp.rglob("scene.mp4")
        # Pad a short scene with its last frame. Trim extra frames at the cue boundary.
        run(
            "ffmpeg", "-v", "error", "-i", clip, "-an", "-vf",
            f"fps={FPS},tpad=stop_mode=clone:stop={shot['frames']}", "-frames:v", shot["frames"],
            "-c:v", "libx264", "-pix_fmt", "yuv420p", tmp / "shot.mp4",
        )
        (tmp / "shot.mp4").replace(target)
    return target.name


CARD_FRAMES = 150   # five seconds: long enough to read the title and its question


def card_shots(lesson):
    """The two silent cards every lesson opens and closes with.

    They are added to the timeline here, not written into the spec's shot list,
    so no lesson can forget them. The texts come from the spec: the title (always
    there), and ``cards`` for the series label, the opening question and the
    closing line. The question and the closing line are set as the lines given:
    a string is one line, a list of strings is that many lines.
    """
    cards = lesson.get("cards") or {}
    opening, closing = cards.get("opening") or {}, cards.get("closing") or {}
    title = lesson["title"]
    common = {"renderer": "manim", "manim_shared": "cards.py", "manim_full_frame": True,
              "frames": CARD_FRAMES}
    return [
        {**common, "id": "card-open", "manim_scene": "OpeningCard", "headline": title,
         "card": {"kicker": cards.get("series", ""), "title": title,
                  "line": card_lines(opening.get("question", ""))}},
        {**common, "id": "card-close", "manim_scene": "ClosingCard", "headline": title,
         "card": {"title": title, "line": card_lines(closing.get("note", ""))}},
    ]


def ordered_shots(lesson):
    """Every shot of a lesson's timeline in order: the opening card, the lesson, the closing card."""
    opening, closing = card_shots(lesson)
    return [opening] + list(lesson["shots"]) + [closing]


def chapter_progress(shots):
    """The header's progress bar for every shot: one segment per chapter, each as
    long as its share of the running time.

    The lengths are measured on the finished timing, so they can only be known
    after every cue has been synthesized: the timeline is therefore measured in
    one pass and rendered in the next. A title card has no chapter; the opening
    card counts for the first chapter and the closing card for the last, so the
    bar's divisions are the chapter cuts themselves.
    """
    if not any((shot.get("course_board") or {}).get("chapter") for shot in shots):
        return {}
    chapters, pending = [], 0
    for shot in shots:
        chapter = (shot.get("course_board") or {}).get("chapter")
        if chapter and (not chapters or chapters[-1]["chapter"] != chapter):
            chapters.append({"chapter": chapter, "frames": pending})
            pending = 0
        if chapters:
            chapters[-1]["frames"] += shot["frames"]
        else:
            pending += shot["frames"]
    sys.path.insert(0, str(CODE / "manim"))
    from tokens import progress_lengths
    segments = progress_lengths([chapter["frames"] for chapter in chapters])
    index = {chapter["chapter"]: position for position, chapter in enumerate(chapters)}
    progress = {shot["id"]: {"segments": segments, "index": index[shot["course_board"]["chapter"]]}
               for shot in shots if (shot.get("course_board") or {}).get("chapter")}
    # The title cards have no chapter, but they are frames of the same video and
    # show the bar too: nothing has been reached on the opening card, everything
    # has by the closing card.
    for shot in shots:
        if not progress or (shot.get("course_board") or {}).get("chapter"):
            continue
        position = -1 if shot["id"] == "card-open" else len(chapters) - 1
        progress[shot["id"]] = {"segments": segments, "index": position}
    return progress


def timeline(lesson, spec, assets, voice, rate, tts=None, music_cues=True):
    tts = tts or DEFAULT_TTS
    frame = 0
    shots = []
    for shot in ordered_shots(lesson):
        cues = []
        speech_frames = 0
        # A card has no narration: its length is its own, and it has no cue.
        spoken_cues = shot.get("cues", [shot]) if (shot.get("speech") or shot.get("cues")) else []
        for cue in spoken_cues:
            # Keyed on what the TTS is actually given: changing a reading in
            # spoken_math (or a lesson's "spoken" overrides) must re-synthesize,
            # not reuse the clip that mispronounced the formula.
            audio = f"voice-{cache_key(spoken(cue['speech'], lesson.get('spoken')), voice, rate, tts)}.wav"
            say(cue["speech"], voice, rate, assets / audio, backend=tts.get("backend", "system"),
                model=tts.get("model"), speaker=tts.get("speaker", "dylan"),
                language=tts.get("language", "Chinese"), instruct=tts.get("instruct", ""),
                device=tts.get("device"), spoken_overrides=lesson.get("spoken"))
            with wave.open(str(assets / audio), "rb") as wav:
                duration = wav.getnframes()
                if duration == 0:
                    raise ValueError(f"{shot['id']}: narration is empty.")
                cue_frames = ceiling(duration * FPS, wav.getframerate())
            # A cue carries what is said as well as what is captioned: the caption
            # is a written summary, the speech is the sentence the TTS reads, and
            # ``spoken`` is the reading it was actually given after the notation
            # was rewritten. The review workbench shows all three.
            cues.append({"from": speech_frames, "frames": cue_frames, "audio": audio,
                         "caption": cue["caption"], "speech": cue["speech"],
                         "spoken": spoken(cue["speech"], lesson.get("spoken"))})
            speech_frames += cue_frames
        if not spoken_cues and "frames" in shot:
            frames = shot["frames"]
        else:
            frames = speech_frames + ceiling(shot.get("pause_ms", 0) * FPS, 1000)
        timed = {**shot, "startFrame": frame, "speechEndFrame": frame + speech_frames,
                 "frames": frames, "voiceCues": cues}
        shots.append(timed)
        frame += frames
    # Every cue is timed now, so each chapter's share of the running time is known
    # and the header can be drawn with it.
    progress = chapter_progress(shots)
    spec_shots = {shot["id"]: shot for shot in ordered_shots(lesson)}
    for timed in shots:
        if timed["renderer"] != "manim":
            continue
        # The clip is keyed on what it shows: the shot's own content, its length,
        # its cue timing and the progress bar. The bar's widths are rounded to
        # pixels, so a reworded sentence re-renders its own shot unless it moved a
        # chapter cut by at least a pixel of the bar.
        scene_input = {**spec_shots[timed["id"]], "frames": timed["frames"]}
        if timed.get("manim_full_frame"):
            scene_input["cue_timing"] = [{"from": cue["from"], "frames": cue["frames"]} for cue in timed["voiceCues"]]
        if timed["id"] in progress:
            scene_input["progress"] = progress[timed["id"]]
            timed["progress"] = progress[timed["id"]]
        timed["video"] = render_manim(scene_input, spec, assets)
    # The history opening is the one chapter the source does not carry. Record
    # how long it ran, so the duration rule measures the lesson proper and the
    # QC report can show the added length separately.
    from history_qc import history_chapter, history_frames
    timing = {"fps": FPS, "width": WIDTH, "height": HEIGHT, "frames": frame, "shots": shots,
              "history_chapter": history_chapter(lesson)}
    timing["history_frames"] = history_frames(timing)
    music = lesson.get("music")
    if music == "original-ambient":
        target = assets / "original-ambient.wav"
        if not target.exists():
            compose_ambient(target)
        timing["music"] = target.name
    elif isinstance(music, str) and music:
        # A recorded or generated bed: copy it into the asset dir so the timeline
        # stays self-contained. Relative paths resolve against the lesson spec.
        source = (spec.parent / music).resolve()
        if not source.is_file():
            raise FileNotFoundError(f"Background music not found: {source}")
        target = assets / f"music{source.suffix}"
        if not target.exists() or target.read_bytes() != source.read_bytes():
            target.write_bytes(source.read_bytes())
        timing["music"] = target.name
        if music_cues:
            # The bed is generated, so it cannot know where the picture cuts. Place a
            # quiet accent on every cut that opens a new chapter, on the real frame.
            chapters, seen = [], set()
            for timed_shot in shots:
                chapter = (timed_shot.get("course_board") or {}).get("chapter") or timed_shot["id"]
                if chapter not in seen:
                    seen.add(chapter)
                    chapters.append(timed_shot["startFrame"])
            cued = assets / f"music-cued{source.suffix}"
            apply_cue_accents(target, cued, chapters, FPS)
            timing["music"] = cued.name
            timing["music_cues"] = chapters
    return timing


def inspect_video(video, timing):
    info = probe(video)
    pictures = [stream for stream in info["streams"] if stream["codec_type"] == "video"]
    voices = [stream for stream in info["streams"] if stream["codec_type"] == "audio"]
    if len(pictures) != 1 or len(voices) != 1:
        raise ValueError("Expected one video and one audio stream.")
    picture = pictures[0]
    if (picture["width"], picture["height"], Fraction(picture["avg_frame_rate"])) != (WIDTH, HEIGHT, FPS):
        raise ValueError("Output size or FPS differs from the timeline.")
    if int(picture["nb_frames"]) != timing["frames"]:
        raise ValueError("Output does not contain exactly the scheduled number of frames.")
    duration = timing["frames"] / FPS
    if (abs(float(info["format"]["duration"]) - duration) > 1 / FPS
            or abs(float(voices[0]["duration"]) - duration) > 2 / FPS):
        raise ValueError("Video or audio duration drifted from the timeline.")
    run("ffmpeg", "-v", "error", "-xerror", "-i", video, "-f", "null", "-")
    sample_rate = 16000
    pcm = run("ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", sample_rate,
              "-f", "s16le", "-", capture_output=True).stdout
    samples = array("h", pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    for shot in timing["shots"]:
        if not shot.get("voiceCues"):
            continue   # a silent shot (a title card) has no narration window
        start = shot["startFrame"] * sample_rate // FPS
        end = shot["speechEndFrame"] * sample_rate // FPS
        if max(map(abs, samples[start:end]), default=0) < 100:
            raise ValueError(f"{shot['id']}: the final narration window is silent.")
    return {"status": "passed", "duration_seconds": duration, "frames": timing["frames"],
            "resolution": [WIDTH, HEIGHT], "fps": FPS, "shots": len(timing["shots"])}


def prepare_preview(spec, output, voice, rate, tts=None, music_cues=True):
    lesson = json.loads(spec.read_text(encoding="utf-8"))
    validate(lesson, spec.parent)
    output.mkdir(parents=True, exist_ok=True)
    with (output / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assets = output / ".assets"
        assets.mkdir(exist_ok=True)
        timing = timeline(lesson, spec, assets, voice, rate, tts, music_cues=music_cues)
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            props = Path(tmp) / "preview-timeline.json"
            write_json(props, timing)
            props.replace(output / props.name)
    print(output / "preview-timeline.json")


def open_studio(output, port, no_open):
    props = output / "preview-timeline.json"
    if not props.is_file():
        props = output / "timeline.json"
    if not props.is_file():
        raise ValueError("Prepare a timeline with the preview command first.")
    render = CODE / "remotion"
    command = [render / "node_modules/.bin/remotion", "studio", "index.tsx", f"--port={port}",
               f"--public-dir={output / '.assets'}", f"--props={props}"]
    if no_open:
        command.append("--no-open")
    run(*command, cwd=render)


def subtitle_text(timing):
    cues = [(shot["startFrame"] + cue["from"], cue) for shot in timing["shots"]
            for cue in shot["voiceCues"]]
    return "\n\n".join(
        f"{i}\n{timestamp(start)} --> {timestamp(start + cue['frames'])}\n{cue['caption']}"
        for i, (start, cue) in enumerate(cues, 1)
    ) + "\n"


def check_duration(timing, bounds):
    """The lesson proper runs as long as its source, within the configured range.

    The history opening is added material the source does not carry, and the
    two title cards are the course's own; the lesson proper is what must match
    the source, so its frames are what is measured.
    """
    if bounds:
        history = timing.get("history_frames", 0)
        duration = (timing["frames"] - history) / timing["fps"]
        if not bounds[0] <= duration <= bounds[1]:
            raise ValueError(f"The lesson without its history opening is {duration:.1f}s "
                             f"(history opening {history / timing['fps']:.1f}s). The configured range is {bounds[0]}–{bounds[1]}s.")


def build(spec, output, voice, rate, browser, concurrency, plate_export=False, duration_bounds=None, tts=None, music_cues=True):
    lesson = json.loads(spec.read_text(encoding="utf-8"))
    validate(lesson)
    output.mkdir(parents=True, exist_ok=True)
    with (output / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assets = output / ".assets"
        assets.mkdir(exist_ok=True)
        timing = timeline(lesson, spec, assets, voice, rate, tts, music_cues=music_cues)
        check_duration(timing, duration_bounds)
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            stage = Path(tmp)
            write_json(stage / "timeline.json", timing)
            render = CODE / "remotion"
            browser_args = [f"--browser-executable={browser}"] if browser else []
            if plate_export:
                encode_lesson(timing, assets, stage, browser, concurrency)
            else:
                run(
                    render / "node_modules/.bin/remotion", "render", "index.tsx", "Lesson",
                    stage / "lesson.mp4", f"--public-dir={assets}", f"--props={stage / 'timeline.json'}",
                    "--codec=h264", f"--concurrency={concurrency}", *browser_args, cwd=render,
                )
            report = inspect_video(stage / "lesson.mp4", timing)
            write_json(stage / "technical-qc.json", report)
            (stage / "lesson.srt").write_text(subtitle_text(timing), encoding="utf-8")
            (stage / "review.md").write_text(
                "# 课程终审\n\n"
                "- [ ] 打开 Obsidian 知识库，确认本课的源片、转写、章节音频和关键帧均可回指。\n"
                "- [ ] 确认教案与分镜中的每个章节和镜头都对应知识库证据，新增内容标明为重构补充。\n"
                "- [ ] 对照原视频时间段与教学稿，确认知识点、例题和采用的约定。\n"
                "- [ ] 数学术语、符号、例题和答案正确。\n"
                "- [ ] 例子与讲解顺序能达成学习目标。\n"
                "- [ ] 逐镜查看画面、字幕和重点提示，确认口播对上。\n"
                "- [ ] 通听配音，检查读音、停顿、音量和截断，确认配乐不盖过讲解。\n"
                "- [ ] 在审片台逐条验收批注，全部 verified 后签收；`--stage ship` 通过才交付。\n",
                encoding="utf-8",
            )
            # Publish QC last so a failed export never looks complete.
            (output / "technical-qc.json").unlink(missing_ok=True)
            (output / "production-qc.json").unlink(missing_ok=True)
            for name in ("lesson.mp4", "lesson.srt", "timeline.json", "review.md", "technical-qc.json"):
                (stage / name).replace(output / name)
    print(output / "lesson.mp4")


def main():
    from course_workflow import add_course_command, execute_course

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    add_course_command(sub)
    new = sub.add_parser("scaffold", help="Start a new lesson from the standing template.")
    new.add_argument("lesson_id")
    new.add_argument("--title", required=True, help="Lesson title, used in the spec and the knowledge base.")
    new_source = new.add_mutually_exclusive_group(required=True)
    new_source.add_argument("--url")
    new_source.add_argument("--media", type=Path)
    new.add_argument("--knowledge", help="Knowledge-base folder name (defaults to the title).")
    new.add_argument("--asr-language")
    new.add_argument("--folder", type=Path, default=ROOT / "lessiondesign")
    ingest = sub.add_parser("ingest", help="Archive a local or YouTube source and its transcript.")
    ingest.add_argument("destination", type=Path)
    source = ingest.add_mutually_exclusive_group(required=True)
    source.add_argument("--media", type=Path)
    source.add_argument("--url")
    ingest.add_argument("--transcript", type=Path)
    ingest.add_argument("--subtitle-langs", default="en,en-orig,en-GB",
                        help="Comma-separated YouTube subtitle languages.")
    ingest.add_argument("--asr-model", default="large-v3",
                        help="ASR model name or local directory. Defaults to large-v3.")
    ingest.add_argument("--asr-backend", choices=("faster-whisper", "qwen3"), default="faster-whisper")
    ingest.add_argument("--asr-language")
    ingest.add_argument("--asr-profile", choices=("default", "nordic-english"), default=None)
    ingest.add_argument("--asr-initial-prompt")
    ingest.add_argument("--asr-device")
    ingest.add_argument("--asr-compute-type")
    ingest.add_argument("--asr-forced-aligner")
    check = sub.add_parser("validate", help="Validate the teaching and shot specification.")
    check.add_argument("spec", type=Path)
    render = sub.add_parser("build", help="Synthesize, render and check a lesson.")
    render.add_argument("spec", type=Path)
    render.add_argument("output", type=Path)
    render.add_argument("--plate-export", action="store_true", help="Export course-board plates with full-rate Manim clips.")
    preview = sub.add_parser("preview", help="Prepare the narration and visuals for Studio.")
    preview.add_argument("spec", type=Path)
    preview.add_argument("output", type=Path)
    studio = sub.add_parser("studio", help="Open a prepared lesson in Remotion Studio.")
    studio.add_argument("output", type=Path)
    studio.add_argument("--port", type=int, default=3000)
    studio.add_argument("--no-open", action="store_true")
    smoke = sub.add_parser("smoke", help="Exercise the pipeline with the bundled test lesson.")
    smoke.add_argument("output", nargs="?", type=Path, default=ROOT / "newvideo/_smoke")
    for command in (render, preview, smoke):
        command.add_argument("--voice", default="Tingting")
        command.add_argument("--rate", default=180, type=int)
    for command in (render, smoke):
        command.add_argument("--browser", type=Path)
        command.add_argument("--concurrency", default=2, type=int)
    args = parser.parse_args()
    if args.command == "scaffold":
        from scaffold import create, report
        spec, targets = create(args.lesson_id, args.title, args.folder, url=args.url, media=args.media,
                               knowledge=args.knowledge, asr_language=args.asr_language)
        validate(spec)
        print(report(args.lesson_id, targets))
    elif args.command == "course":
        execute_course(args)
    elif args.command == "ingest":
        record_source(args.destination.resolve(), media=args.media, url=args.url,
                      transcript=args.transcript, model=args.asr_model,
                      asr_backend=args.asr_backend, asr_language=args.asr_language,
                      asr_profile=args.asr_profile, asr_initial_prompt=args.asr_initial_prompt,
                      asr_device=args.asr_device, asr_compute_type=args.asr_compute_type,
                      forced_aligner=args.asr_forced_aligner,
                      subtitle_languages=args.subtitle_langs)
    elif args.command == "validate":
        validate(json.loads(args.spec.read_text(encoding="utf-8")), args.spec.parent)
        print("Lesson specification validated.")
    elif args.command == "build":
        build(args.spec.resolve(), args.output.resolve(), args.voice, args.rate, args.browser, args.concurrency,
              args.plate_export)
    elif args.command == "preview":
        prepare_preview(args.spec.resolve(), args.output.resolve(), args.voice, args.rate)
    elif args.command == "studio":
        open_studio(args.output.resolve(), args.port, args.no_open)
    else:
        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=True)
        if not (output / "source/source.json").exists():
            with tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / "source.wav"
                say(FIXTURES.joinpath("source.txt").read_text(encoding="utf-8"),
                    args.voice, args.rate, source, **DEFAULT_TTS)
                record_source(output / "source", media=source, transcript=FIXTURES / "source.txt")
        build(FIXTURES / "lesson.json", output, args.voice, args.rate, args.browser, args.concurrency,
              tts=DEFAULT_TTS)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        if error.stderr:
            print(error.stderr, file=sys.stderr)
        sys.exit(str(error))
    except (OSError, ValueError, TypeError, KeyError) as error:
        sys.exit(str(error))
