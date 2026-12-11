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
| 1 source | `--stage source` | ASR transcript + keyframes land in `originvideo/` |
| 2 script | `--stage script` | lesson spec validates; terms registered |
| 3 build | `--stage build` | Manim renders, TTS synthesises, Remotion composites |
| 4 verify | `--stage verify` | `production-qc.json` all sections `passed` |
| 5 review | contact sheet + frames | eyes on every shot's final frame |

`--stage verify` runs every gate automatically: narration sync, motion, layout,
**terminology**, knowledge base. A failing gate raises instead of exporting, so
the report is the evidence, not a formality.

Review order for a finished build: extract each shot's last frame, build a 4×6
contact sheet, inspect the frames that the sheet renders too small to judge
(formulas, 3D shots), then read `production-qc.json`.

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

## When the request is a review

Audit in this order and report findings as a table (rule, where, detail):
terminology → notation consistency → quantifiers in theorem statements →
LaTeX usage → layout → motion. Fix in the spec, never by patching rendered
frames, then rebuild so the gates re-run.
