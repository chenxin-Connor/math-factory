---
name: math-course-video
description: Produce a mathematics lecture video in the math-factory pipeline (source video → narration → Manim/Remotion → QC). Use when building or revising a lesson, adding a formula to a shot, or reviewing a course for mathematical correctness. Not for general video editing outside this pipeline.
---

# Math Course Video

Turn a source lecture into a Chinese course video in `math-factory`. The pipeline
is `code/pipeline.py course <lesson>.pipeline.json`, and every lesson is a spec
(`lessiondesign/lesson-NN.json`) plus a scene file (`lesson-NN-scenes.py`).

Three things decide whether the result is acceptable, and none of them are
visible in a contact sheet:

1. **Formulas are real LaTeX.** `Text` places glyphs with Pango and cannot produce
   math spacing or large operators; `MathTex` runs `latex → dvi → dvisvgm → SVG`.
   Any formula on screen goes through `MathTex`/`formula()`. Chinese prose goes
   through `words()`/`Text`, and `\text{}` must stay ASCII — pdflatex cannot set CJK.
2. **Mathematical terminology is strictly correct.** Standard name, English
   original, notation and quantifiers must agree across narration, captions,
   the knowledge base and the scene source. Read
   [references/terminology.md](references/terminology.md) before writing or
   reviewing a lesson; it defines the rules and the review procedure.
3. **Nothing overlaps and nothing is static.** `code/layout_qc.py` checks the
   scene graph render-free; the motion check rejects a shot that never animates.

## Workflow

| Stage | Command | Gate that must pass |
|---|---|---|
| 0 scaffold | `pipeline.py scaffold <id> --title … --url …` | spec skeleton validates, scene file compiles |
| 1 source | `--stage source` | ASR transcript + keyframes land in `originvideo/` |
| 2 script | `--stage script` | lesson spec validates; terms registered |
| 3 build | `--stage build` | Manim renders, TTS synthesises, Remotion composites |
| 4 verify | `--stage verify` | `production-qc.json` all sections `passed` |
| 5 review | `--stage review` | human notes on the timeline, resolved and re-checked |
| 6 music | `render.music_cues` | bed + accents that land on the chapter cuts |
| 7 ship | `--stage ship` | automated gates + a signed human review of this render |

`--stage verify` runs every gate automatically: narration sync, motion, layout,
**terminology**, knowledge base. A failing gate raises instead of exporting, so
the report is the evidence, not a formality.

## Standing requirements for every lesson

1. **Duration 8–10 minutes.** `duration_seconds: [480, 600]` in the pipeline
   manifest; the build fails outside the range. A lesson that runs short is a
   lesson missing beats (an example, a summary card, a "why this hypothesis"
   beat), not a lesson to be padded with slower speech.
2. **Spoken copy.** Narration is something a teacher says out loud: short
   sentences, ordinary connectives, an occasional question to the viewer. No
   written-style clause chains, no 首先/其次/因此 ladders, no announcer tone. The
   written register belongs to captions and formulas; the spoken register
   belongs to `speech`. Both must still pass the terminology gate — colloquial
   never means imprecise.
3. **Human review on the timeline.** Nothing ships on automated gates alone.
   Open the workbench (`--stage review`), read the notes, resolve them, then let
   the workbench re-capture the same frame so a `fixed` note can be compared
   before/after and marked `verified`. When every note is verified the reviewer
   signs the render off in the workbench; the sign-off is bound to the video's
   fingerprint, so a rebuild invalidates it. `--stage ship` refuses to pass
   without it. Read
   [references/review-loop.md](references/review-loop.md) before the first review
   of a course; it defines the note kinds, the status machine and the MCP bridge.
4. **Music follows the picture.** A locally generated bed plus accents placed on
   the chapter cuts (`render.music_cues`). See
   [references/music.md](references/music.md).

Starting a new lesson: follow
[references/new-lesson.md](references/new-lesson.md) — scaffold, then the stage
gates in order, then the common failures table.

Review order for a finished build: extract each shot's last frame, build a 4×6
contact sheet, inspect the frames that the sheet renders too small to judge
(formulas, 3D shots), read `production-qc.json`, then open the review workbench.

## Non-obvious constraints

- Chapters in the spec must match the knowledge-base labels exactly, or the KB
  silently drops the chapter.
- A shot may use `manim_scene` to point at another class (for example a
  `ThreeDScene`); `layout_qc` and the renderer both honour it.
- `MathTex` needs a TeX install on `PATH`; `pipeline.run()` prepends the env's
  `bin` so a symlinked TinyTeX works without activating the environment.
- Speech text is hashed for TTS caching: changing a caption re-renders only the
  affected shots, which makes a terminology fix cheap to rebuild.
- Prefer local models (Qwen TTS, local MusicGen) — the project avoids paid APIs.
- Subtitles are external only: `lesson.srt` ships next to `lesson.mp4` and nothing is
  burned into the picture. Ship the two together; a player that auto-loads the SRT
  renders it in its own size, which is expected.
- Standing defaults live in `code/defaults.py` (8–10 minutes, local TTS, music
  accents); a manifest may narrow them, never silently drop them.
- After changing the pipeline, a template or any gate, run `python code/selftest.py`
  and keep it green: it checks the defaults, spec validation, the terminology and
  layout gates on built lessons, the review sign-off state machine and the scaffold.

## When the request is a review

Audit in this order and report findings as a table (rule, where, detail):
terminology → notation consistency → quantifiers in theorem statements →
LaTeX usage → layout → motion. Fix in the spec, never by patching rendered
frames, then rebuild so the gates re-run.
