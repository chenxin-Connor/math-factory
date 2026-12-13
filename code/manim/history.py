"""The history board: where the lesson's question came from.

Every lesson opens with the history of its question, on one board: a vertical
timeline on the left that lights up year by year as the narration reaches it,
and on the right a picture, a formula and a line or two of prose that change in
place with each sentence. Earlier rows stay on the board, so the story reads as
one page.

The board is shared by every lesson and holds no mathematics of its own: a
lesson fills in ``visual.timeline``, one entry per cue::

    "visual": {"diagram": "history", "timeline": [
        {"label": "1885 魏尔斯特拉斯", "stage": "polynomial", "formula": "…LaTeX…",
         "note": ["一行说明", "第二行"]}, …]}

``label`` is the text of the timeline row, ``stage`` the picture (see
``STAGES``), ``formula`` a LaTeX line, ``note`` up to three short lines. A
lesson that needs a picture this file does not have adds a builder to
``STAGES`` in its own scene module through ``scene.history_stages``; the
timeline and the page turn are always the ones defined here.
"""
from __future__ import annotations

import math

import numpy as np
from manim import (
    Arrow, Axes, Create, Dot, DOWN, FadeIn, FadeOut, GrowArrow, LEFT, Line, RIGHT,
    Text, Transform, UP, VGroup, VMobject,
)

import tokens as T

# Geometry of the page, in Manim units before the board is centred in the
# content area: the timeline column on the left, the picture, the formula and
# the prose on the right.
SPINE_X, ROW_X = -5.3, -5.0
ROW_TOP, ROW_STEP = 2.05, 0.58
FIGURE = (1.55, 1.18)        # centre of the picture's axes
FIGURE_WIDTH, FIGURE_HEIGHT, FIGURE_TOP = 5.2, 1.45, 1.2
COLUMN_X = -1.2               # left edge of the formula and the prose
FORMULA_Y, NOTE_Y, NOTE_STEP = 0.2, -0.62, 0.5
NOTE_LIMIT = 3               # a line or three; the board is not an essay


def _words(value, role="note", color=None):
    spec = T.style(role)
    return T.fit(Text(value, font=T.CJK, font_size=spec["font_size"], color=color or spec["color"]))


def _tag(tex, role="formula_tag"):
    return T.math(tex, role=role)


def _curve(axes, xs, ys, color, width=3.4):
    curve = VMobject(color=color, stroke_width=width)
    curve.set_points_smoothly([axes.c2p(x, y) for x, y in zip(xs, ys) if y is not None])
    return curve


def _eta(x):
    """exp(-1/(1-x^2)) on |x| < 1, else 0: the lesson's bump, unnormalised."""
    t = 1.0 - x * x
    return math.exp(-1.0 / t) if t > 0 else 0.0


def bernstein_abs(n):
    """The degree-n Bernstein polynomial of |x| on [-1, 1]: a real polynomial
    that approximates the continuous function with the corner, which is what
    the Weierstrass theorem promises."""
    xs = np.linspace(-1.0, 1.0, 241)
    out = []
    for x in xs:
        t = (x + 1.0) / 2.0
        total = 0.0
        for k in range(n + 1):
            total += math.comb(n, k) * t ** k * (1 - t) ** (n - k) * abs(2.0 * k / n - 1.0)
        out.append(total)
    return xs, np.array(out)


def _mollified(xs, values, k=6.0, width=241):
    """values convolved with the bump k·eta(k·): the average of the function
    over a shrinking interval, which is how the bump smooths."""
    grid = np.linspace(xs[0], xs[-1], width)
    data = np.interp(grid, xs, values)
    step = grid[1] - grid[0]
    kernel = np.array([[_eta(k * (x - point)) for point in grid] for x in grid])
    return xs, (kernel @ data) / kernel.sum(axis=1)


# ── the pictures ───────────────────────────────────────────────────────
def _axes():
    return Axes(
        x_range=[-1.5, 1.5, 0.5], y_range=[0, FIGURE_TOP, 0.5],
        x_length=FIGURE_WIDTH, y_length=FIGURE_HEIGHT, tips=False,
        axis_config={"color": T.LINE, "stroke_width": 2, "include_ticks": False},
    ).move_to([FIGURE[0], FIGURE[1], 0])


def stage_polynomial(axes):
    """f = |x|, with its corner, and a polynomial hugging it."""
    xs = np.linspace(-1.0, 1.0, 241)
    f = np.abs(xs)
    _, p = bernstein_abs(6)
    return VGroup(
        _curve(axes, xs, f, T.BLUE),
        _curve(axes, xs, p, T.INK, width=3.0),
        _tag(r"f").move_to(axes.c2p(-1.22, 0.78)),
        _tag(r"p").move_to(axes.c2p(1.22, 0.42)),
    )


def stage_gauss(axes):
    """The bell kernel of the classical proof, wide to begin with."""
    xs = np.linspace(-1.5, 1.5, 361)
    return VGroup(_curve(axes, xs, np.exp(-(xs / 1.0) ** 2), T.INK, width=3.4))


def bell(width):
    xs = np.linspace(-1.5, 1.5, 361)
    return _curve(_axes(), xs, np.exp(-(xs / width) ** 2), T.INK, width=3.4)


def stage_dirac(axes):
    """A narrow tall function: one term of a sequence that narrows."""
    xs = np.linspace(-0.5, 0.5, 301)
    return VGroup(_curve(axes, xs, spike(4.0, 0.76), T.CORAL))


def spike(frequency, height):
    """One term of the narrowing sequence, of peak ``height``: the narrower
    term is drawn taller, as the Dirac sequence asks."""
    return [height * _eta(frequency * x) for x in np.linspace(-0.5, 0.5, 301)]


def _narrow(axes, frequency, height):
    xs = np.linspace(-0.5, 0.5, 301)
    return _curve(axes, xs, spike(frequency, height), T.CORAL)


def arrow(axes):
    return Arrow(axes.c2p(0, 0), axes.c2p(0, FIGURE_TOP * 0.97), buff=0, color=T.CORAL, stroke_width=3.4)


def _cornered():
    """f with a corner, lifted above the axis so a bump can travel beneath."""
    xs = np.linspace(-1.0, 1.0, 241)
    return xs, 0.42 + 0.5 * np.abs(xs)


def stage_mollify(axes):
    xs, values = _cornered()
    _, smooth = _mollified(xs, values)
    xs_b = np.linspace(-0.9, -0.7, 61)
    bump = _curve(axes, xs_b, [0.3 * _eta(10.0 * (x + 0.8)) for x in xs_b], T.MINT, width=3.0)
    return VGroup(
        _curve(axes, xs, values, T.BLUE),
        _curve(axes, xs, smooth, T.MINT, width=3.0),
        bump,
        _tag(r"f").move_to(axes.c2p(-1.22, 0.78)),
        _tag(r"\eta * f").move_to(axes.c2p(1.26, 0.72)),
    )


def bump_at(axes, centre):
    xs = np.linspace(centre - 0.1, centre + 0.1, 61)
    return _curve(axes, xs, [0.3 * _eta(10.0 * (x - centre)) for x in xs], T.MINT, width=3.0)


def stage_eta(axes):
    xs = np.linspace(-1.0, 1.0, 241)
    return VGroup(
        _curve(axes, xs, [2.72 * _eta(x) for x in xs], T.MINT, width=3.4),
        Line(axes.c2p(-1, 0), axes.c2p(1, 0), color=T.GOLD, stroke_width=5),
        _tag(r"\|x\| < 1").move_to(axes.c2p(0, 0.36)),   # inside the bump, clear of its base line
    )


def stage_today(axes):
    xs, values = _cornered()
    _, smooth = _mollified(xs, values)
    # The smoothed curve hugs f, so f is drawn wide under it and the mint
    # curve on top: both stay visible where they run together.
    return VGroup(
        _curve(axes, xs, values, T.BLUE, width=6.5),
        _curve(axes, xs, smooth, T.MINT, width=3.0),
        _tag(r"f").move_to(axes.c2p(-1.22, 0.78)),
        _tag(r"\delta_k * f").move_to(axes.c2p(1.3, 0.66)),
    )


STAGES = {
    "polynomial": stage_polynomial,
    "gauss": stage_gauss,
    "dirac": stage_dirac,
    "mollify": stage_mollify,
    "eta": stage_eta,
    "distribution": stage_dirac,   # δ, now an object with a definition of its own
    "today": stage_today,
}

# How a picture continues inside its own cue: the bell narrows in place, the
# bump travels along f, the spike becomes the arrow that stands for its limit.
BEATS = {
    "gauss": lambda axes, group: [("transform", bell(0.45)), ("transform", bell(0.2))],
    "dirac": lambda axes, group: [("transform", _narrow(axes, 8.0, 1.0)),
                                 ("transform", _narrow(axes, 16.0, 1.18))],
    "distribution": lambda axes, group: [("arrow", arrow(axes))],
    "mollify": lambda axes, group: [("replace", 2, bump_at(axes, 0.8)),
                                   ("replace", 2, bump_at(axes, 0.0))],
}


def history_board(scene):
    """Draw and narrate the history board on a full-frame lesson scene."""
    shot = scene.shot
    rows = shot.get("visual", {}).get("timeline") or []
    cues = shot.get("cue_timing") or []
    stages = {**STAGES, **getattr(scene, "history_stages", {})}
    if not rows or len(rows) != len(cues):
        raise ValueError(f"{shot['id']}: visual.timeline needs one entry per narration cue "
                         f"({len(rows)} entries, {len(cues)} cues).")
    for index, row in enumerate(rows):
        if row.get("stage") not in stages:
            raise ValueError(f"{shot['id']}: visual.timeline[{index}] names the picture "
                             f"'{row.get('stage')}', which no scene draws.")
        if len(row.get("note") or []) > NOTE_LIMIT:
            raise ValueError(f"{shot['id']}: visual.timeline[{index}] carries more than {NOTE_LIMIT} lines of note.")

    def place(mobject, x, y):
        return mobject.move_to([x, y, 0], aligned_edge=LEFT)

    # The page before the first sentence: the spine with the years to come.
    centres = [ROW_TOP - ROW_STEP * index for index in range(len(rows))]
    spine = Line([SPINE_X, centres[-1], 0], [SPINE_X, centres[0], 0], color=T.RULE, stroke_width=3)
    dots = [Dot([SPINE_X, y, 0], radius=0.07, color=T.RULE) for y in centres]
    labels = [place(_words(row["label"]), ROW_X, y) for row, y in zip(rows, centres)]
    lit = place(_words(rows[0]["label"], role="emphasis"), ROW_X, centres[0])
    scene.add(spine, *dots)

    axes = _axes()
    scene.add(axes)
    current = {"picture": None, "formula": None, "notes": []}

    def swap(old, new, run_time=0.55):
        """Change one line of the right column in place: the old leaves upward,
        the new arrives from below, so the reader's eye stays on the spot."""
        if old is None:
            scene.play(FadeIn(new, shift=UP * 0.12), run_time=run_time)
        else:
            scene.play(FadeOut(old, shift=UP * 0.12), FadeIn(new, shift=UP * 0.12), run_time=run_time)

    for index, (row, cue) in enumerate(zip(rows, cues)):
        offset = 0.12 if index == 0 else 0.2
        # ── the timeline row of this sentence ──
        scene.cue(index, offset)
        scene.play(FadeIn(labels[index], shift=RIGHT * 0.12),
                  Transform(dots[index], Dot([SPINE_X, centres[index], 0], radius=0.07, color=T.MINT)),
                  run_time=0.4)
        if index:
            scene.play(Transform(labels[index - 1], place(_words(rows[index - 1]["label"]), ROW_X, centres[index - 1])),
                      Transform(labels[index], place(_words(row["label"], role="emphasis"), ROW_X, centres[index])),
                      run_time=0.4)
        else:
            scene.play(Transform(labels[0], lit), run_time=0.3)

        # ── the picture, the formula and the prose of this sentence ──
        same_picture = index and rows[index - 1]["stage"] == row["stage"]
        picture = current["picture"] if same_picture else stages[row["stage"]](axes)
        if same_picture:
            pass                                    # the bump goes on travelling
        elif current["picture"] is not None:
            scene.play(FadeOut(current["picture"]), FadeIn(picture), run_time=0.6)
        else:
            scene.play(Create(picture), run_time=0.9)
        current["picture"] = picture
        for beat in (BEATS.get(row["stage"]) or (lambda axes, group: []))(axes, picture):
            kind = beat[0]
            if kind == "transform":
                target = beat[1]
                scene.play(Transform(picture[0], target), run_time=0.8)
            elif kind == "arrow":
                # The spike leaves and the arrow that stands for its limit
                # takes its place inside the picture, so the next sentence
                # clears both together.
                # The arrow stays in the scene (GrowArrow put it there) until the
                # next sentence fades the whole picture out; taking it out of
                # the scene here would leave the picture empty.
                scene.play(FadeOut(picture[0]), GrowArrow(beat[1]), run_time=0.8)
                picture.remove(picture[0])
                picture.add(beat[1])
            elif kind == "replace":
                scene.play(Transform(picture[beat[1]], beat[2]), run_time=0.8)

        unchanged = index and row.get("formula") == rows[index - 1].get("formula")
        if row.get("formula") and not unchanged:      # the same formula stays on the board
            formula = T.math(row["formula"], role="formula_small")
            if formula.width > 6.4:
                formula.scale_to_fit_width(6.4)
            # A tall formula (fractions, integrals, norms) is lowered so its top
            # stays clear of the picture's axis; a short one sits at the usual line.
            top_limit = axes.c2p(0, 0)[1] - 0.14
            place(formula, COLUMN_X, min(FORMULA_Y, top_limit - formula.height / 2))
            swap(current["formula"], formula, run_time=0.6)
            current["formula"] = formula
        elif not row.get("formula") and current["formula"] is not None:
            scene.play(FadeOut(current["formula"]), run_time=0.4)
            current["formula"] = None

        # The lines of prose leave and arrive together: a sentence is often
        # only a few seconds long, and one line at a time left the last line
        # of a sentence arriving after the sentence had ended.
        if current["notes"]:
            scene.play(*[FadeOut(note, shift=UP * 0.1) for note in current["notes"]], run_time=0.25)
        notes = [place(_words(line), COLUMN_X, NOTE_Y - NOTE_STEP * line_index)
                for line_index, line in enumerate(row.get("note") or [])]
        if notes:
            scene.play(*[FadeIn(note, shift=RIGHT * 0.1) for note in notes], run_time=0.3)
        current["notes"] = notes
