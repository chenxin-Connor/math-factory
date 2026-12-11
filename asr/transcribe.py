"""Transcribe a local audio file and emit txt/srt/vtt/json.

The default backend remains faster-whisper for compatibility.  ``--backend
qwen3`` uses Qwen3-ASR and can use Qwen3-ForcedAligner for fine timestamps.
"""

import argparse
import json
import pathlib
import subprocess


NORDIC_ENGLISH_PROMPT = (
    "Spoken English from a Nordic speaker, possibly with a Danish, Norwegian, "
    "Swedish, Finnish, or Icelandic accent. Transcribe in English. Preserve mathematical "
    "terminology, names, symbols, and units. Use standard international English spelling."
)


def fmt_ts(seconds: float, comma: bool = False) -> str:
    ms = int(round(seconds * 1000))
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    sep = "," if comma else "."
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{millis:03d}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("audio")
    parser.add_argument("--backend", choices=("faster-whisper", "qwen3"), default="faster-whisper")
    parser.add_argument("--model", default="large-v3")
    parser.add_argument("--forced-aligner", default=None)
    parser.add_argument("--device", default=None)
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--language", default=None)
    parser.add_argument("--profile", choices=("default", "nordic-english"), default="default")
    parser.add_argument("--initial-prompt", default=None)
    parser.add_argument("--out-prefix", default=None)
    parser.add_argument("--word-timestamps", action="store_true")
    parser.add_argument("--condition-on-previous-text", action="store_true")
    parser.add_argument("--temperature", type=float, default=0.0)
    args = parser.parse_args()

    language = args.language
    initial_prompt = args.initial_prompt
    if args.profile == "nordic-english":
        language = language or "en"
        initial_prompt = " ".join(filter(None, (NORDIC_ENGLISH_PROMPT, initial_prompt)))

    audio = pathlib.Path(args.audio)
    prefix = pathlib.Path(args.out_prefix or audio.with_suffix("").as_posix())
    prefix.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    plain = []
    srt_chunks = []
    vtt_chunks = ["WEBVTT", ""]
    if args.backend == "qwen3":
        import torch
        from qwen_asr import Qwen3ASRModel

        device = args.device or ("cuda:0" if torch.cuda.is_available() else "cpu")
        if device.startswith("cuda") and not torch.cuda.is_available():
            raise RuntimeError("Qwen3 ASR requested CUDA, but PyTorch cannot initialize the GPU driver.")
        dtype = torch.float16 if device.startswith("cuda") else torch.float32
        kwargs = {"dtype": dtype, "device_map": device, "max_inference_batch_size": 1,
                  "max_new_tokens": 512}
        if args.forced_aligner:
            kwargs["forced_aligner"] = args.forced_aligner
            kwargs["forced_aligner_kwargs"] = {"dtype": dtype, "device_map": device}
        model = Qwen3ASRModel.from_pretrained(args.model, **kwargs)
        qwen_languages = {"en": "English", "zh": "Chinese", "de": "German", "fr": "French",
                          "es": "Spanish", "it": "Italian", "auto": None}
        qwen_language = qwen_languages.get(language, language)
        result = model.transcribe(
            audio=str(audio), language=qwen_language,
            return_time_stamps=bool(args.forced_aligner),
        )[0]
        language = result.language or language or "unknown"
        if result.time_stamps:
            segments = result.time_stamps
        else:
            duration = float(subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(audio)], text=True))
            segments = [type("Segment", (), {"text": result.text, "start_time": 0.0,
                                               "end_time": duration})()]
        print(f"language={language}")
        for segment in segments:
            text = segment.text.strip()
            start = float(segment.start_time)
            end = float(segment.end_time)
            rows.append({"start": round(start, 3), "end": round(end, 3), "text": text})
            plain.append(text)
            index = len(rows)
            srt_chunks.append(f"{index}\n{fmt_ts(start, True)} --> {fmt_ts(end, True)}\n{text}\n")
            vtt_chunks.append(f"{fmt_ts(start)} --> {fmt_ts(end)}\n{text}\n")
            print(f"[{start:7.2f} -> {end:7.2f}] {text}")
    else:
        from faster_whisper import WhisperModel

        model = WhisperModel(args.model, device=args.device or "cpu", compute_type=args.compute_type)
        segments, info = model.transcribe(
            str(audio), language=language, beam_size=args.beam_size,
            vad_filter=True, vad_parameters={"min_silence_duration_ms": 300},
            initial_prompt=initial_prompt, word_timestamps=args.word_timestamps,
            condition_on_previous_text=args.condition_on_previous_text,
            temperature=args.temperature,
        )
        print(f"language={info.language} prob={info.language_probability:.3f} duration={info.duration:.1f}s")
        for segment in segments:
            text = segment.text.strip()
            rows.append(
                {
                    "start": round(segment.start, 3), "end": round(segment.end, 3),
                    "text": text, "no_speech_prob": round(segment.no_speech_prob, 4),
                    "avg_logprob": round(segment.avg_logprob, 4),
                    **({"words": [{"start": round(word.start, 3), "end": round(word.end, 3),
                                    "word": word.word} for word in (segment.words or [])]}
                       if args.word_timestamps else {}),
                }
            )
            plain.append(text)
            index = len(rows)
            srt_chunks.append(f"{index}\n{fmt_ts(segment.start, True)} --> {fmt_ts(segment.end, True)}\n{text}\n")
            vtt_chunks.append(f"{fmt_ts(segment.start)} --> {fmt_ts(segment.end)}\n{text}\n")
            print(f"[{segment.start:7.2f} -> {segment.end:7.2f}] {text}")

    prefix.with_suffix(".txt").write_text(" ".join(plain) + "\n", encoding="utf-8")
    prefix.with_suffix(".tsv").write_text(
        "start\tend\ttext\n" + "".join(f"{r['start']}\t{r['end']}\t{r['text']}\n" for r in rows), encoding="utf-8"
    )
    prefix.with_suffix(".json").write_text(
        json.dumps({"language": language if args.backend == "qwen3" else info.language,
                    "segments": rows}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    prefix.with_suffix(".srt").write_text("\n".join(srt_chunks), encoding="utf-8")
    prefix.with_suffix(".vtt").write_text("\n".join(vtt_chunks), encoding="utf-8")
    print(f"wrote {prefix}.txt/.tsv/.json/.srt/.vtt  segments={len(rows)}")


if __name__ == "__main__":
    main()
