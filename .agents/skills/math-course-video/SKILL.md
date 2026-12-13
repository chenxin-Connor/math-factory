---
name: math-course-video
description: Produce a mathematics lecture video in the math-factory pipeline (source video → narration → Manim/Remotion → QC). Use when building or revising a lesson, adding a formula to a shot, or reviewing a course for mathematical correctness. Not for general video editing outside this pipeline.
---

# Math Course Video

Turn a source lecture into a Chinese course video in `math-factory`. The pipeline
is `code/pipeline.py course <lesson>.pipeline.json`, and every lesson is a spec
(`lessiondesign/lesson-NN.json`) plus a scene file (`lesson-NN-scenes.py`).

**Read [references/design-principles.md](references/design-principles.md) first.**
It is the design brief of the whole pipeline: the 3Blue1Brown principles the
lessons follow, the visual language (colour, type, layout, motion), the hard
production rules with the gate that enforces each one, and the checklist every
lesson must clear before delivery. Every requirement below is expanded there.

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
3. **Nothing overlaps and nothing is static.** `code/layout_qc.py`
   checks the scene graph render-free — formulas as well as prose. The motion
   check rejects a shot that never animates,
   and `opens_blank` rejects a shot that still shows an empty board half a
   second after it cuts in.
4. **The narration points at the mathematics.** When a sentence is about one
   term of a formula, that term alone turns gold while it is spoken about; the
   rest of the line keeps its colour and brightness. See [references/visual-continuity.md](references/visual-continuity.md#指着讲focus).
5. **The TTS never sees raw notation.** `code/spoken_math.py` rewrites the
   notation into how a teacher says it before synthesis, and the build stops on a
   symbol it cannot read. See [references/narration.md](references/narration.md).

## Workflow

| Stage | Command | Gate that must pass |
|---|---|---|
| 0 scaffold | `pipeline.py scaffold <id> --title … --url …` | spec skeleton validates, scene file compiles |
| 1 source | `pipeline.py course <manifest> --stage source` | ASR transcript + keyframes land in `originvideo/` |
| 2 script | edit the spec; `pipeline.py validate <spec>` | spec validates; terms registered |
| 3 build | `… --stage build` | Manim renders, TTS synthesises, Remotion composites |
| 4 verify | `… --stage verify` | `production-qc.json` all sections `passed` |
| 5 review | `… --stage review` | human notes on the timeline, resolved and re-checked |
| 6 music | `render.music_cues` | bed + accents that land on the chapter cuts |
| share | `code/deploy_lesson.py <lesson>` | the public URL serves files the size of the local MP4 and SRT |
| 7 ship | `… --stage ship` | automated gates + a signed human review of this render |

Uploading a render for the reviewer to watch is not delivery: `--stage ship` decides
whether a render may be delivered.

`--stage verify` runs every gate automatically: narration sync, motion, layout,
**terminology**, **speech** (register, restatement, TTS-readable notation),
knowledge base. A failing gate raises instead of exporting, so the report is the
evidence, not a formality.

## Standing requirements for every lesson

1. **The lesson keeps its source's length and content.** No compression, no
   padding: the lesson runs within `DURATION_TOLERANCE` of the source video
   (`code/defaults.py`), and the build fails outside that range. A lesson that
   runs short has dropped content — restore it from the transcript; do not slow
   the speech down to fill time.
2. **Content follows the source, completely.** The order of work is fixed:
   extract the source transcript and its mathematics completely → digest and
   organize it → only then write the narration. Do not simplify, abbreviate or
   re-order a proof to save screen space: the proof keeps every step the source
   takes, in the source's order. Pedagogy may add a summary or a picture, never
   remove a step. Every shot in a chapter with source timestamps must cite the
   moments it covers (`source`), so a gap in the original argument shows up in
   `production-qc.json` as a coverage failure.
3. **Spoken copy.** Narration is something a teacher says out loud: short
   sentences, ordinary connectives, an occasional question to the viewer. No
   written-style clause chains, no 首先/其次/因此 ladders, no announcer tone. The
   written register belongs to captions and formulas; the spoken register
   belongs to `speech`. Both must still pass the terminology gate — colloquial
   never means imprecise. Two rules carry most of the weight and both are gates
   (`code/speech_qc.py`): **a cue never restates the clause it just said** (the
   clearest sign of generated padding), and **no announcer phrasing** (换句话说、
   这正是、值得注意的是、这一点很关键、首先其次最后). Read
   [references/narration.md](references/narration.md) before writing a script.
4. **Human review on the timeline.** Nothing ships on automated gates alone.
   Open the workbench (`--stage review`), read the notes, resolve them, then let
   the workbench re-capture the same frame so a `fixed` note can be compared
   before/after and marked `verified`. When every note is verified the reviewer
   signs the render off in the workbench; the sign-off is bound to the video's
   fingerprint, so a rebuild invalidates it. `--stage ship` refuses to pass
   without it. Read
   [references/review-loop.md](references/review-loop.md) before the first review
   of a course; it defines the note kinds, the status machine and the MCP bridge.
5. **The boards are planned before the script is written.** Every board states
   what it teaches, its layout and its animation (`boards[]`: `purpose`,
   `layout`, `items`, `animation`); the narration is then written onto that
   plan. `validate` rejects a lesson whose board plan is missing or incomplete.
   Design the picture first and the script stops sounding generated. See
   [references/design-principles.md](references/design-principles.md).
6. **Navigation: flip between modules, scroll inside a module.** A chapter is
   one board. Related facts, steps of a proof and successive cases appear on
   that board one by one; when the board is full the camera scrolls down
   (`ScrollBoard`), carrying the earlier rows into the next shot. Rows appear
   one at a time, each while its sentence is spoken, written slowly enough to
   read. Rows already written stay on the board above the new line and scroll
   up as the argument grows; a shot never shows only its current line. A page is
   written from the top down like a sheet of paper: the first row sits just under
   the header, and the camera moves only when the next row would fall off the
   page. A board never opens with its first row low in the frame and empty space
   above it. Every
   row is written and scrolled inside its own shot, and the cut lands on the
   same view, so the board never jumps. Only a change of chapter or object clears the screen, with a transition. See
   [references/visual-continuity.md](references/visual-continuity.md).
7. **Screen wording is professional.** Captions, headlines and board text use
   standard mathematical wording; metaphors and chat phrasing ("四条账", "把 f(x)
   拉进积分") stay out of them. `term_qc`'s `register` rule rejects them; speech
   stays natural but never replaces a standard name with a nickname. A chapter label
   is a name the viewer reads (the first chapter is 引子), never a production
   stage such as 开场.
8. **One type system.** Text on screen is sized and coloured only through
   `code/manim/tokens.py`: a scene names a *role* (`chapter`, `headline`,
   `statement`, `formula`, `formula_small`, `formula_tag`, `note`, `emphasis`,
   `warning`, `label`, `tag`, and on the title cards `kicker`,
   `card_title`, `card_note`) and never writes a font size or a colour literal;
   `validate` fails the lesson when the scene file does. The role sizes are the
   course owner's standard, accepted on 2026-12-13: chapter name 30 bold mint,
   headline 30 white regular, statement 30, formula 28, prose 26 (supporting
   line 25, label on a curve 22). Never change a size on your own initiative or
   to fill a frame; if the type seems too small or too large, raise it with the
   owner, who decides. The header of every
   board is drawn by `tokens.header`. A mathematical object keeps one colour in
   formulas and pictures for the whole lesson (`tokens.IDENTITY`; `math()`
   colours it automatically), a fixed board is shown at the size its roles give
   and is never enlarged to fill the frame (`tokens.fill_frame` only centres it;
   the course owner's rule is continuity over filling: smaller type is there so
   one page holds more of an argument and the lesson scrolls and flips less), and
   a pinned figure changes only through
   `ScrollBoard.morph`, so the new shape keeps scrolling with its axes. The chapter
   progress runs along the bottom edge of every frame, title cards included,
   as wide as the frame, one segment per chapter, each as long as that
   chapter's share of the running time; the pipeline measures every cue first and
   hands the widths to each scene, and `validate` fails a lesson whose
   `course_board.total` or `part` disagrees with its chapters.
9. **Subtitles carry the English original of every mathematical term.** The
   spoken Chinese name appears with its English name in the caption the first
   time it is on screen, for example 标准磨光子（standard mollifier）. `term_qc`
   fails a lesson whose registered term never shows its English original.
10. **Music follows the picture.** A locally generated bed plus accents placed on
   the chapter cuts (`render.music_cues`). See
   [references/music.md](references/music.md).
11. **Every lesson opens with its subject and closes with its through-line.** The
   timeline starts with a title card carrying the lesson's title and the question
   it answers, and ends with a card carrying the title and the line the lesson
   followed. The pipeline inserts both cards (`card-open`, `card-close`, 5 s each,
   silent, music only) and takes their text from the spec's `cards`: the question
   is `objectives[0]`; the closing line is the lesson's through-line, one to three
   lines. A lesson states what it is about before its first word of narration and
   answers its opening question at the end. See
   [references/design-principles.md §2.6](references/design-principles.md#26-片头与片尾).
12. **Every lesson opens with the history of its question.** Before the first
    word of the lesson's own content, one chapter named 历史背景 (added to every
    course) tells where the question came from: why it was posed and when, who solved it and how the
    solution developed, and what the state of the subject is today — and from
    there leads into the lesson. It sits after the title card and before the
    first chapter of the source (引子), on a single board: a timeline on the left
    whose rows light up with the narration and stay, and on the right a picture,
    a formula and a line or two of prose that change in place with each sentence
    (`code/manim/history.py`, driven by the shot's `visual.timeline`). The
    rules, all enforced by `code/history_qc.py` before a build starts:
    - The source video has no such passage. The chapter is an addition, it
      carries no `source` timestamps, and its time is not counted when the lesson
      is compared with the source's length (`check_duration` subtracts
      `history_frames`); the source's own content is still neither compressed
      nor padded.
    - Every sentence is dated and sourced: each cue carries `history: {year,
      sources: [id…]}`, years are written in Arabic numerals everywhere a reader
      sees them (`1950年`, never `一九五零年`; `spoken_math` reads a year digit
      by digit for the TTS) and rise in order, and at least three distinct years appear; the last cue (the present
      state and the lead into the lesson) has `year: null`. `history.sources`
      lists each cited work with its title and a URL; the workbench shows the
      list under the board.
    - The chapter runs one to three minutes (60–180 s). It is the only part of
      a lesson that is allowed to make the video longer than its source, and
      the course owner has accepted that every lesson is longer by this much.
      It covers three things and stays on them: the history of the problem
      (why and when it arose), how it developed (who solved it and how the
      solution took shape) and the present state; it does not turn into a
      general biography or a second lecture. A lesson is never compressed to
      make room for it.
    - The mathematics must be right and must not be confused with the lesson's
      theorem. A famous theorem that is close to but different from the lesson's
      (魏尔斯特拉斯多项式逼近 for lesson-02) may be named here and nowhere else;
      `terms.forbidden` allows it only on a history shot, board or concept that
      also carries the word that keeps the two apart (`allow: {chapter,
      requires}`). Every term and every person named in it is registered in `terms`
      and the caption gives its English original.
    - The chapter is marked as an addition wherever the pipeline writes the
      source: the knowledge base lists it as 补充讲解（非原片内容） (`knowledge.extra_chapters`).
    See
    [references/design-principles.md §2.7](references/design-principles.md#27-历史背景).

The look to match is the render of lesson-02 that the course owner accepted on
2026-12-13 as the pipeline's standard
([assets/reference-lesson-02.jpg](assets/reference-lesson-02.jpg): definition, three
properties on one board, rows beside a pinned figure, the scrolling proof, one bump
transformed in place, the 3D surface; [assets/reference-lesson-02-continuity.jpg]
(assets/reference-lesson-02-continuity.jpg): the same board carrying its rows across
three shots; [assets/reference-lesson-02-cards.jpg](assets/reference-lesson-02-cards.jpg):
the opening and closing cards every lesson has). A new lesson is compared against these
pictures, not against its own previous draft. The history board is
[assets/reference-lesson-02-history.jpg](assets/reference-lesson-02-history.jpg).

Starting a new lesson: follow
[references/new-lesson.md](references/new-lesson.md) — scaffold, then the stage
gates in order, then the common failures table. Revising a lesson after review
notes is section 7 of the same file: which file each kind of note is fixed in, what
a rebuild costs, how to look at the changed shots.

Review order for a finished build: look at the frames before trusting the report.
`code/shot_frames.py <lesson> <shot>…` tiles the opening frames of the named shots
(`--offsets` for frames later in a shot); contact sheets render formulas too small to
judge, so open the strips of the formula-heavy and 3D shots. Then read
`production-qc.json` and open the review workbench.
In the workbench, read the「原片与教案」tab first: the source transcript with its
timestamps and the lesson's own plan (chapter division, what each board teaches,
the formulas it shows), so the review judges fidelity to the source and not only
polish.
Judge the render against the checklist in
[references/design-principles.md §4](references/design-principles.md#四交付前总检查表):
content, boards, motion, wording, delivery. A lesson is done when every box is
tickable.

## Non-obvious constraints

- Chapters in the spec must match the knowledge-base labels exactly, or the KB
  silently drops the chapter.
- A shot may use `manim_scene` to point at another class (for example a
  `ThreeDScene`); `layout_qc` and the renderer both honour it.
- `MathTex` needs a TeX install on `PATH`; `pipeline.run()` prepends the env's
  `bin` so a symlinked TinyTeX works without activating the environment.
- Speech text is hashed for TTS caching, **after** `spoken_math.spoken()` has
  rewritten it: changing a reading rule or a lesson's `spoken` override
  re-synthesizes every affected cue, and changing a caption re-renders only that
  shot.
- Prefer local models (Qwen TTS, local MusicGen) — the project avoids paid APIs.
- Subtitles are external only: `lesson.srt` ships next to `lesson.mp4` and nothing is
  burned into the picture. Ship the two together; a player that auto-loads the SRT
  renders it in its own size, which is expected.
- Standing defaults live in `code/defaults.py` (source-relative duration, local
  TTS, music accents); a manifest may narrow them, never silently drop them.
- After changing the pipeline, a template or any gate, run `python code/selftest.py`
  and keep it green: it checks the defaults, spec validation, the terminology and
  layout gates on built lessons, the review sign-off state machine and the scaffold.

## When the request is a review

Audit in this order and report findings as a table (rule, where, detail):
terminology → notation consistency → quantifiers in theorem statements →
LaTeX usage → layout → motion. Fix in the spec, never by patching rendered
frames, then rebuild so the gates re-run.
