"""Run the reference-led production workflow for a single course lesson."""
import fcntl
import json
import math
import sys
import tempfile
from pathlib import Path

from pipeline import (
    DEFAULT_TTS, ROOT, build, check_duration, inspect_video, open_studio, prepare_preview, probe,
    ordered_shots, record_source, required_text, run, subtitle_text, validate, write_json,
)
from knowledge_base import build_knowledge_base
from defaults import DURATION_TOLERANCE, MUSIC_CUES
from review_gate import review_status

DEFAULT_MODEL = ROOT / "asr/models/large-v3"


def configured_model(value, folder, fallback):
    if not value:
        return fallback
    candidate = Path(value)
    if candidate.is_absolute() or value.startswith(".") or (folder / candidate).exists():
        return (folder / candidate).resolve()
    return value


def add_course_command(subparsers):
    command = subparsers.add_parser("course", help="Produce or verify a lesson from a reference and a course manifest.")
    command.add_argument("manifest", type=Path)
    command.add_argument("--stage", choices=("source", "knowledge", "preview", "studio", "build", "verify", "review", "ship"),
                         default="build",
                         help="ship = every automated gate plus a signed human review of this render.")
    command.add_argument("--browser", type=Path, help="Override the Remotion rendering browser.")
    command.add_argument("--port", type=int, default=3000, help="Studio port.")
    command.add_argument("--no-open", action="store_true", help="Start Studio without opening a browser tab.")
    command.add_argument("--readback", action="store_true", help="Also transcribe the final MP4 with Faster Whisper.")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path, content):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        draft = Path(tmp) / path.name
        write_json(draft, content)
        draft.replace(path)


def source_archive(archive, reference, folder):
    media_input = (folder / reference["media"]).resolve() if reference.get("media") else None
    url = reference.get("url")
    if media_input and url:
        raise ValueError("Specify either reference.media or reference.url, not both.")
    if not archive.exists():
        transcript = (folder / reference["transcript"]).resolve() if reference.get("transcript") else None
        if not (media_input or url):
            raise ValueError("Provide exactly one reference.media or reference.url to create the source archive.")
        record_source(archive, url=url, media=media_input, transcript=transcript,
                      subtitle_languages=reference.get("subtitle_languages", "en,en-orig,en-GB"))
    metadata_path = archive / "source.json"
    if not metadata_path.is_file():
        raise ValueError(f"The supplied reference archive has no source.json: {archive}")
    with (archive / ".reference.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        metadata = read_json(metadata_path)
        requested_source = url or (str(media_input) if media_input else None)
        if requested_source and requested_source != metadata["source"]:
            raise ValueError(f"The configured reference differs from the original video archived at {archive}.")
        media = archive / metadata["media"]
        audio = archive / "audio.wav"
        if not media.is_file() or not audio.is_file():
            raise ValueError(f"The supplied reference archive is missing the media or extracted audio: {archive}")
        if not any(stream["codec_type"] == "video" for stream in probe(media)["streams"]):
            raise ValueError("The course reference must contain a video stream.")
        transcripts = sorted(
            file.name for file in archive.iterdir() if file.is_file()
            and (file.name.startswith(("transcript.", "asr.")) or file.suffix == ".vtt")
        )
        if not any(name in transcripts for name in ("transcript.md", "transcript.txt", "transcript.srt", "transcript.vtt", "asr.json")):
            model = configured_model(
                reference.get("asr_model"), folder,
                "Qwen/Qwen3-ASR-1.7B" if reference.get("asr_backend") == "qwen3" else DEFAULT_MODEL,
            )
            with tempfile.TemporaryDirectory(dir=archive) as tmp:
                command = [sys.executable, ROOT / "asr/transcribe.py", audio,
                           "--backend", reference.get("asr_backend", "faster-whisper"),
                           "--model", model, "--word-timestamps", "--out-prefix", Path(tmp) / "asr"]
                if reference.get("asr_language"):
                    command += ["--language", reference["asr_language"]]
                if reference.get("asr_profile"):
                    command += ["--profile", reference["asr_profile"]]
                if reference.get("asr_initial_prompt"):
                    command += ["--initial-prompt", reference["asr_initial_prompt"]]
                if reference.get("asr_forced_aligner"):
                    command += ["--forced-aligner", reference["asr_forced_aligner"]]
                if reference.get("asr_device"):
                    command += ["--device", reference["asr_device"]]
                if reference.get("asr_compute_type"):
                    command += ["--compute-type", reference["asr_compute_type"]]
                run(*command)
                for file in Path(tmp).glob("asr.*"):
                    file.replace(archive / file.name)
                    if file.name not in transcripts:
                        transcripts.append(file.name)
        if metadata.get("transcripts") != sorted(transcripts):
            metadata["transcripts"] = sorted(transcripts)
            atomic_json(metadata_path, metadata)
    return {"source": metadata["source"], "duration_seconds": metadata["duration_seconds"],
            "media": str(media), "audio": str(audio),
            "transcripts": [str(archive / name) for name in metadata["transcripts"]]}


def environment():
    """Tool versions and the commit that produced this render, for reproducibility."""
    def version(*command):
        result = run(*command, capture_output=True, text=True)
        return " ".join(result.stdout.split())[:120]
    data = {}
    for name, command in (
        ("python", (sys.executable, "--version")),
        ("manim", (sys.executable, "-m", "manim", "--version")),
        ("ffmpeg", ("ffmpeg", "-version")),
        ("git", ("git", "-C", ROOT, "rev-parse", "--short", "HEAD")),
    ):
        try:
            data[name] = version(*command)
        except Exception as error:  # a missing optional tool must not block a build
            data[name] = f"unavailable ({type(error).__name__})"
    remotion = ROOT / "code/remotion/node_modules/remotion/package.json"
    if remotion.is_file():
        data["remotion"] = json.loads(remotion.read_text(encoding="utf-8")).get("version")
    return data


def verify_export(output, lesson, bounds, reference, readback, model, knowledge_path=None, spec=None,
                  require_signoff=False):
    from course_qc import motion_check, narration_check

    movie = output / "lesson.mp4"
    timed = read_json(output / "timeline.json")
    check_duration(timed, bounds)
    # The timeline is the lesson's shots between the two cards the pipeline adds.
    expected = ordered_shots(lesson)
    if [shot["id"] for shot in timed["shots"]] != [shot["id"] for shot in expected]:
        raise ValueError("The final timeline does not correspond to the current shot specification.")
    for shot, scheduled in zip(expected, timed["shots"]):
        if any(scheduled.get(key) != value for key, value in shot.items()):
            raise ValueError(f"{shot['id']}: the final timeline is stale. Build the current specification first.")
    technical = inspect_video(movie, timed)
    captions = output / "lesson.srt"
    if captions.read_text(encoding="utf-8") != subtitle_text(timed):
        raise ValueError("The exported SRT does not match the narration cue timeline.")
    report = {
        "technical": technical,
        "reference": reference,
        "narration": narration_check(run, movie, timed, output / ".assets"),
        "manim": motion_check(run, movie, timed),
    }
    if report["manim"].get("opens_blank"):
        raise ValueError("Opening check failed: " + "; ".join(
            f"{item['shot']} shows {item['seen']} of {item['shown']} ink pixels at frame {item['frame']}"
            for item in report["manim"]["opens_blank"]))
    if spec is not None:
        from layout_qc import layout_check

        layout = layout_check(spec, timed)
        report["layout"] = layout
        if layout["problems"]:
            raise ValueError("Layout check failed: " + "; ".join(
                f"{item['shot']} {item['kind']} {item.get('a', '')}" for item in layout["problems"]))
    if spec is not None:
        from term_qc import terminology_check

        terminology = terminology_check(spec)
        report["terminology"] = terminology
        if terminology["problems"]:
            raise ValueError("Terminology check failed: " + "; ".join(
                f"{item['rule']} {item['where']} {item['detail']}" for item in terminology["problems"]))
    if spec is not None:
        from speech_qc import speech_check_spec

        speech = speech_check_spec(lesson)
        report["speech"] = {key: value for key, value in speech.items() if key != "spoken"}
        report["spoken_narration"] = speech["spoken"]
        if speech["problems"]:
            raise ValueError("Speech check failed: " + "; ".join(
                f"{item['where']} {item['detail']}" for item in speech["problems"]))
    if knowledge_path is not None:
        manifest = knowledge_path / "kb-manifest.json"
        if not manifest.is_file():
            raise ValueError(f"Knowledge base manifest is missing: {manifest}")
        knowledge = read_json(manifest)
        from source_coverage import source_coverage_check
        coverage = source_coverage_check(lesson, knowledge)
        report["source_coverage"] = coverage
        if coverage["fidelity"] == "full" and coverage["problems"]:
            raise ValueError("Source coverage failed: " + "; ".join(
                f"{item['chapter']} {item['detail']}" for item in coverage["problems"]))
        report["knowledge_base"] = {
            "path": str(knowledge_path),
            "schema": knowledge.get("schema"),
            "lesson_id": knowledge.get("lesson_id"),
            "source_sha256": knowledge.get("source_sha256"),
            "transcript_sha256": knowledge.get("transcript_sha256"),
            "chapters": len(knowledge.get("chapters", [])),
            "concepts": len(knowledge.get("concepts", [])),
            "visual_style": knowledge.get("style", {}).get("id"),
        }
    # The history opening, now on the measured timeline: its length is known
    # exactly, and it is not counted against the source's length.
    from history_qc import history_check
    report["history"] = history_check(lesson, lesson_id=(spec.stem if spec is not None else None), timeline=timed)
    report["duration"] = {
        "total_seconds": timed["frames"] / timed["fps"],
        "history_seconds": timed.get("history_frames", 0) / timed["fps"],
        "lesson_seconds": (timed["frames"] - timed.get("history_frames", 0)) / timed["fps"],
        "bounds": list(bounds) if bounds else None,
    }
    if report["history"]["status"] == "failed":
        raise ValueError("History opening check failed on the timeline: " + "; ".join(
            f"{item['rule']} {item['where']} {item['detail']}" for item in report["history"]["problems"]))
    from continuity import continuity_check
    report["continuity"] = continuity_check(lesson)
    report["environment"] = environment()
    # The human gate runs even on --stage verify, so the report always shows
    # whether the current render has been reviewed; --stage ship enforces it.
    report["review"] = review_status(output)
    atomic_json(output / "production-qc.json", report)
    if require_signoff and not report["review"]["ok"]:
        raise ValueError("Review gate failed: " + "; ".join(report["review"]["problems"]))
    if readback:
        target = output / "readback"
        target.mkdir(exist_ok=True)
        command = [sys.executable, ROOT / "asr/transcribe.py", movie,
                   "--backend", reference.get("asr_backend", "faster-whisper"),
                   "--model", model, "--word-timestamps", "--out-prefix", target / "spoken"]
        if reference.get("asr_language"):
            command += ["--language", reference["asr_language"]]
        if reference.get("asr_profile"):
            command += ["--profile", reference["asr_profile"]]
        if reference.get("asr_initial_prompt"):
            command += ["--initial-prompt", reference["asr_initial_prompt"]]
        if reference.get("asr_forced_aligner"):
            command += ["--forced-aligner", reference["asr_forced_aligner"]]
        if reference.get("asr_device"):
            command += ["--device", reference["asr_device"]]
        if reference.get("asr_compute_type"):
            command += ["--compute-type", reference["asr_compute_type"]]
        run(*command)
        report["audio_readback"] = str(target / "spoken.json")
        atomic_json(output / "production-qc.json", report)
    print(output / "production-qc.json")


def validate_knowledge_alignment(lesson, knowledge_path):
    """Ensure every storyboard chapter has a source or explicitly added chapter."""
    manifest = knowledge_path / "kb-manifest.json"
    if not manifest.is_file():
        raise ValueError(f"Knowledge base manifest is missing: {manifest}")
    knowledge = read_json(manifest)
    chapter_names = {chapter.get("label") for chapter in knowledge.get("chapters", [])}
    missing = []
    for shot in lesson.get("shots", []):
        chapter = shot.get("course_board", {}).get("chapter")
        if chapter and chapter not in chapter_names:
            missing.append(f"{shot['id']}: {chapter}")
    if missing:
        raise ValueError("Shots reference chapters absent from the knowledge base: " + ", ".join(missing))


def execute_course(args):
    if args.readback and args.stage not in ("build", "verify"):
        raise ValueError("Use --readback with --stage build or --stage verify.")
    manifest = args.manifest.resolve()
    config = read_json(manifest)
    folder = manifest.parent
    reference = config["reference"]
    archive = (folder / required_text(reference, "archive")).resolve()
    spec = (folder / required_text(config, "spec")).resolve()
    output = (folder / required_text(config, "output")).resolve()
    knowledge_path = (folder / config.get("knowledge_base", f"../obsidian/{manifest.stem}")).resolve()
    render = config.get("render", {})
    voice = render.get("voice", "Tingting")
    rate = render.get("rate", 185)
    tts = {**DEFAULT_TTS, **render.get("tts", {})}
    # Standing target for a course lesson: the length of its own source video, so
    # the content is neither compressed nor padded. A manifest may set explicit
    # bounds; omitting the field inherits the source-relative rule.
    bounds = config.get("duration_seconds")
    if bounds is None:
        source_seconds = None
        source_meta = archive / "source.json"
        if source_meta.is_file():
            source_seconds = read_json(source_meta).get("duration_seconds")
        if not source_seconds:
            raise ValueError("No source duration to size the lesson against: set duration_seconds in the manifest.")
        low, high = DURATION_TOLERANCE
        bounds = [round(source_seconds * low), round(source_seconds * high)]
    if bounds is not None and (
        not isinstance(bounds, list) or len(bounds) != 2
        or any(type(value) not in (int, float) or not math.isfinite(value) for value in bounds)
        or not 0 < bounds[0] <= bounds[1]
    ):
        raise ValueError("duration_seconds must be [minimum, maximum] in seconds.")
    output.mkdir(parents=True, exist_ok=True)
    if args.stage == "review":
        # The human gate: notes go into review.json, an Agent reads them over MCP,
        # and a rebuild re-captures the same frames for the before/after check.
        if not (output / "timeline.json").is_file():
            raise ValueError(f"Build the lesson first: no timeline at {output / 'timeline.json'}")
        sys.path.insert(0, str(ROOT / "code/review-studio"))
        from server import serve

        serve(args.port, output.name, open_browser=not args.no_open)
        return
    materials = source_archive(archive, reference, folder)
    atomic_json(output / "reference.json", materials)
    if args.stage == "source":
        print(output / "reference.json")
        return
    lesson_data = read_json(spec) if spec.is_file() else {"id": manifest.stem, "title": manifest.stem}
    build_knowledge_base(archive, spec if spec.is_file() else None, knowledge_path, lesson_data=lesson_data)
    if args.stage == "knowledge":
        print(knowledge_path)
        return
    if not spec.is_file():
        raise ValueError(f"Reference and knowledge base are ready. Write the teaching and shot specification at {spec}.")
    lesson = read_json(spec)
    validate(lesson, spec.parent)
    validate_knowledge_alignment(lesson, knowledge_path)
    # Every lesson opens with the history of its question, told on its own
    # evidence; the build stops here, before any rendering, when it is missing.
    from history_qc import history_check

    history = history_check(lesson, lesson_id=manifest.stem)
    if history["status"] == "failed":
        raise ValueError("History opening check failed: " + "; ".join(
            f"{item['rule']} {item['where']} {item['detail']}" for item in history["problems"]))
    if args.stage in ("preview", "studio"):
        prepare_preview(spec, output, voice, rate, tts, music_cues=render.get("music_cues", MUSIC_CUES))
        check_duration(read_json(output / "preview-timeline.json"), bounds)
        if args.stage == "studio":
            open_studio(output, args.port, args.no_open)
        return
    if args.stage == "build":
        browser = args.browser.resolve() if args.browser else None
        build(spec, output, voice, rate, browser, render.get("concurrency", 6),
              plate_export=render.get("plate_export", True), duration_bounds=bounds, tts=tts,
              music_cues=render.get("music_cues", MUSIC_CUES))
    model = configured_model(
        reference.get("asr_model"), folder,
        "Qwen/Qwen3-ASR-1.7B" if reference.get("asr_backend") == "qwen3" else DEFAULT_MODEL,
    )
    with (output / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.stage == "build":
            atomic_json(output / "preview-timeline.json", read_json(output / "timeline.json"))
        verification_reference = {**materials, "asr_backend": reference.get("asr_backend", "faster-whisper"),
                                  "asr_forced_aligner": reference.get("asr_forced_aligner"),
                                  "asr_device": reference.get("asr_device"),
                                  "asr_compute_type": reference.get("asr_compute_type"),
                                  "asr_language": reference.get("asr_language"),
                                  "asr_profile": reference.get("asr_profile"),
                                  "asr_initial_prompt": reference.get("asr_initial_prompt")}
        verify_export(output, lesson, bounds, verification_reference, args.readback, model, knowledge_path, spec,
                      require_signoff=args.stage == "ship")
        if args.stage == "ship":
            print(f"shippable: {output / 'lesson.mp4'}")
