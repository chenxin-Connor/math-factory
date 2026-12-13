"""Full-frame Manim scenes for the approximation theorem lesson.

Visual language is the course's (``code/manim/tokens.py``): a flat neutral
canvas, white formulas in which every object keeps its own colour (``f`` blue,
the mollifier mint, ``\delta_k`` coral, ``\varepsilon`` gold, ``A`` green), and
the same colour on the curve that names the object. Real function plots are
sampled from the actual mollifier so the shapes are mathematically faithful.
"""
import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code" / "manim"))
from scroll_board import ScrollBoard as _ScrollBoard


from manim import (
    Arrow, Axes, Create, DashedLine, Dot, DOWN, FadeIn, FadeOut, GrowArrow, LEFT, Line,
    MathTex, Polygon, RIGHT, Transform, RoundedRectangle, Scene, SurroundingRectangle, Text, ThreeDAxes,
    ThreeDScene, UP, VGroup, VMobject, Write, config, DEGREES,
)

import tokens as _tokens
from tokens import (
    BLUE, CORAL, CJK, CONTENT, FIELD, GOLD, GREEN, HEADER, PANEL, INK, LINE, MINT, MUTED, PAPER, RULE,
    MATH as _MATH, fill_frame, fit, header, math as _math, style,
)

class ScrollBoard(_ScrollBoard):
    """The lesson's scrolling board, with the figures this lesson pins beside it.

    ``visual.figure`` in a shot names one of the ``figure_*`` builders below; the
    picture sits in the right column and stays put while the argument scrolls on
    the left, so a property and the curve it describes are on screen together.
    """

    # ── the pinned figures ───────────────────────────────────────────────
    def build_figure(self, name):
        builder = getattr(self, "figure_" + name.replace("-", "_"), None)
        return builder() if builder else None

    def _figure_axes(self, y_max=1.0, x_len=4.9, y_len=3.4):
        return Axes(x_range=[-1.6, 1.6, 0.5], y_range=[0, y_max, 0.5],
                    x_length=x_len, y_length=y_len, tips=False,
                    axis_config={"color": LINE, "stroke_width": 2, "include_ticks": True,
                                 "tick_size": 0.05})

    def _figure_curve(self, axes, k=1.0, color=MINT, width=3.6):
        from manim import VMobject
        xs = np.linspace(-1.6, 1.6, 600)
        pts = [axes.c2p(x, k * eta_1d(k * x)) for x in xs]
        curve = VMobject(color=color, stroke_width=width)
        curve.set_points_smoothly(pts)
        return curve

    def _figure_tag(self, tex, color=MUTED, role="formula_tag"):
        return formula(tex, role=role, color=color)

    def _tag_beside_axis(self, tex, color, axes):
        """A tag under the origin, to the left of the vertical axis.

        The axis runs down to the ball drawn below it, so a tag centred on the
        axis is crossed by the line. The tag sits beside the line instead.
        """
        tag = self._figure_tag(tex, color)
        origin = axes.c2p(0, 0)
        return tag.move_to([origin[0] - 0.2 - tag.width / 2, origin[1] - 0.5, 0])

    def _ball_mark(self, axes, half, tex, color):
        """The fixed ball as a bracket under the axis, its tag at its right end.

        The bracket hangs just below the axis: drawn on the axis it hid the
        ticks, and the tag at the axis level was crossed by the axis and by the
        flat part of the curve.
        """
        drop = DOWN * 0.14
        ball = Line(axes.c2p(-half, 0) + drop, axes.c2p(half, 0) + drop,
                    color=color, stroke_width=5)
        ball_tag = self._figure_tag(tex, color).next_to(ball, RIGHT, buff=0.12)
        return VGroup(ball, ball_tag)

    def figure_dirac_properties(self):
        """δ_k ≥ 0, ∫δ_k = 1 and the mass outside a fixed ball vanishing.

        One picture for the three properties: the same bump is shaded for the
        integral, then squeezed so its support sits inside a fixed ε-ball. The
        scene animates it row by row (see ``figure_beat``), so each property is
        spoken while its own change happens on the right.
        """
        axes = self._figure_axes(y_max=1.05, y_len=2.35)
        group = VGroup(axes)
        group.axes = axes
        group.curve = self._figure_curve(axes, 1.0, CORAL)
        group.add(group.curve)
        tag = self._tag_beside_axis(r"k = 1", CORAL, axes)
        group.tag = tag
        group.add(tag)
        return group

    def figure_support_shrinks(self):
        """The support of δ_k is a ball of radius 1/k; it swallows into B_{δ/2}.

        Drawn for the two cases of the outside estimate: a general Dirac
        sequence needs f bounded, while the explicit one has supp δ_k = B̄_{1/k},
        which for large k sits inside the ball the proof fixes.
        """
        # The peak of k·η(kx) is k/e, so the axis is sized for the largest k the
        # figure reaches (k = 6 here): the curve then never leaves the frame.
        axes = self._figure_axes(y_max=2.4, y_len=3.4)
        group = VGroup(axes)
        group.axes = axes
        group.curve = self._figure_curve(axes, 1.0, CORAL)
        group.add(group.curve)
        # the fixed ball B_{δ/2}, drawn as a bracket under the axis
        half = 0.62
        ball, ball_tag = self._ball_mark(axes, half, r"B_{\delta/2}", BLUE)
        group.add(ball, ball_tag)
        group.ball = VGroup(ball, ball_tag)
        tag = self._tag_beside_axis(r"k = 1", CORAL, axes)
        group.tag = tag
        group.add(tag)
        return group

    def figure_beat(self, beat):
        """Change the pinned figure when the narration reaches a property.

        Called from ``ScrollBoard`` between rows, with the row index, so the
        picture and the spoken property change together.
        """
        figure = getattr(self, "figure", None)
        if figure is None or not hasattr(figure, "axes"):
            return
        axes, curve, tag = figure.axes, figure.curve, figure.tag

        if hasattr(figure, "ball") and not hasattr(figure, "area"):
            # figure_support_shrinks: squeeze the bump until its support sits
            # inside the fixed B_{δ/2} bracket drawn under the axis.
            # p06-10 introduces the two cases (rows 11-16): the bump stays at k=1
            # while the estimate is set up. p06-11 is where k is taken large
            # (rows 13-14 there), so the squeeze belongs to that shot.
            k = 3.0 if beat in (13, 14) else (6.0 if beat >= 15 else 1.0)
            if k == 1.0:
                return
            target = self._figure_curve(axes, k, CORAL)
            new_tag = self._tag_beside_axis(rf"k = {int(k)}", CORAL, axes)
            self.morph(figure, {"curve": target, "tag": new_tag})
            return

        if beat <= 1:
            # First property (δ_k ≥ 0): the bump is already on screen, nothing to change.
            return
        if beat == 2:      # ∫ δ_k = 1: the area under the bump is exactly one
            area = area_under(axes, lambda x: eta_1d(x), -1, 1, GOLD, 0.26)
            figure.add(area)
            self.play(FadeIn(area), run_time=0.7)
            figure.area = area
        elif beat == 3:    # mass concentrates at the origin as k grows
            if hasattr(figure, "area"):
                self.play(FadeOut(figure.area), run_time=0.4)
            half = 0.62
            ball, ball_tag = self._ball_mark(axes, half, r"B_{\varepsilon}", BLUE)
            figure.add(ball, ball_tag)
            self.play(Create(ball), FadeIn(ball_tag), run_time=0.5)
            target = self._figure_curve(axes, 4.0, CORAL)
            new_tag = self._tag_beside_axis(r"k \to \infty", CORAL, axes)
            self.morph(figure, {"curve": target, "tag": new_tag}, run_time=1.0)
            figure.ball = VGroup(ball, ball_tag)


_CJK = CJK


def words(value, size=None, color=None, role="note", math=False):
    """Chinese prose on the board. Pass a role; size and colour follow from it."""
    spec = style(role)
    result = Text(value, font=_MATH if math else _CJK,
                  font_size=size or spec["font_size"], color=color or spec["color"])
    return fit(result)


def formula(tex_source, size=None, color=None, role="formula", parts=()):
    """Typeset real LaTeX (latex -> dvi -> dvisvgm -> vector paths).

    Size and colour come from the role. Without an explicit colour every known
    object is drawn in its own colour, the same one its curve wears.
    """
    return _math(tex_source, role=role, color=color, size=size, parts=parts)


def area_under(axes, fn, x0, x1, color=GOLD, opacity=0.22):
    """Filled region under a sampled curve, drawn as a closed polygon."""
    xs = np.linspace(x0, x1, 120)
    top = [axes.c2p(x, fn(x)) for x in xs]
    base = [axes.c2p(x1, 0), axes.c2p(x0, 0)]
    return Polygon(*top, *base, color=color, stroke_width=0).set_fill(color, opacity=opacity)


def panel(width, height, color=LINE, fill=PANEL):
    return RoundedRectangle(width=width, height=height, corner_radius=0.16,
                           color=color, stroke_width=2).set_fill(fill, opacity=1)


def eta_1d(x):
    """exp(-1/(1-u^2)) for u^2 < 1, else 0. Peak value is e^{-1} ~ 0.368."""
    t = 1.0 - x * x
    return math.exp(-1.0 / t) if t > 0 else 0.0


def eta_1d_scaled(x, k):
    return eta_1d(k * x) * k


class LessonMotion(Scene):
    opening = False     # nothing has been drawn in this shot yet
    OPENING_FRAMES = 6  # the first move of a shot starts within 0.2 s

    def construct(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.board = self.shot["course_board"]
        self.camera.background_color = PAPER
        self.decor()
        self.opening = True
        drawn = {id(mobject) for mobject in self.mobjects}
        diagram = self.shot.get("visual", {}).get("diagram", "steps")
        handler = getattr(self, "diagram_" + diagram.replace("-", "_"), None)
        if handler:
            handler()
        else:
            self.steps()
        # The content is scaled to fill the frame: the object being discussed is
        # the largest thing on screen, whatever units the layout above used.
        fill_frame(self, drawn)

    # ── timing helpers ───────────────────────────────────────────────────

    def play(self, *animations, **kwargs):
        self.opening = False
        return super().play(*animations, **kwargs)
    def cue(self, index, offset=0.15):
        cues = self.shot["cue_timing"]
        if index >= len(cues):
            return
        cue = cues[index]
        target = (cue["from"] + cue["frames"] * offset) / config.frame_rate
        frames = math.floor((target - self.renderer.time) * config.frame_rate + 1e-7)
        if self.opening and index == 0 and frames > self.OPENING_FRAMES:
            # The first move of a shot starts at once. Waiting for a point inside
            # the first sentence left the board empty for seconds while the
            # narration had already begun.
            frames = self.OPENING_FRAMES
        if frames >= 1:
            self.wait(frames / config.frame_rate)

    # ── shared frame ─────────────────────────────────────────────────────
    def decor(self):
        self.add(header(self.board["chapter"], self.shot["headline"],
                         self.board["part"], self.board["total"], self.shot.get("progress")))

    # ── 0 history ─────────────────────────────────────────────────────────
    def diagram_history(self):
        """The story of the question, on the board every lesson shares."""
        from history import history_board

        history_board(self)

    # ── 1 opening ─────────────────────────────────────────────────────────
    def diagram_opening(self):
        """A jagged continuous curve, then the smooth approximant hugging it."""
        axes = Axes(x_range=[-3.6, 3.6, 1], y_range=[-1.6, 1.6, 1],
                    x_length=8.4, y_length=3.5,
                    axis_config={"color": LINE, "stroke_width": 2, "include_ticks": False},
                    ).move_to(DOWN * 0.72)
        x = np.linspace(-3.2, 3.2, 400)
        jag = 0.42 * np.sin(6 * x) + 0.26 * np.sin(13 * x + 0.7) + 0.12 * np.cos(23 * x)
        smooth = 0.42 * np.sin(6 * x) + 0.26 * np.sin(13 * x + 0.7)
        rough = VMobject(color=BLUE, stroke_width=3.2)
        rough.set_points_smoothly([axes.c2p(t, v) for t, v in zip(x, jag)])
        fine = VMobject(color=MINT, stroke_width=3.4)
        fine.set_points_smoothly([axes.c2p(t, v) for t, v in zip(x, smooth)])
        self.add(axes)
        self.cue(0, 0.18)
        self.play(Create(rough), run_time=1.0)
        label_rough = words("连续 f", role="label", color=BLUE)
        self.add(label_rough.move_to(LEFT * 4.6 + UP * 1.18))
        self.cue(1, 0.25)
        self.play(Create(fine), run_time=1.0)
        label_fine = words("光滑 g", role="label", color=MINT).move_to(LEFT * 4.6 + UP * 0.62)
        self.play(FadeIn(label_fine, shift=RIGHT * 0.15), run_time=0.5)
        gap = formula(r"\| f - g \|_{\infty,A} \;\longrightarrow\; 0", role="formula").move_to(UP * 1.98)
        self.play(Write(gap), run_time=0.8)

    # ── 2 mollifier ───────────────────────────────────────────────────────
    def _eta_axes(self, y_max=0.62, x_len=10.6, y_len=3.0):
        return Axes(x_range=[-1.55, 1.55, 0.5], y_range=[0, y_max, 0.5],
                    x_length=x_len, y_length=y_len,
                    tips=False,
                    axis_config={"color": LINE, "stroke_width": 2, "include_ticks": True,
                                 "tick_size": 0.05},
                    ).move_to(DOWN * 0.5)

    def _eta_curve(self, axes, scale=1.0, color=MINT, k=1.0, width=3.6):
        xs = np.linspace(-1.6, 1.6, 600)
        pts = [axes.c2p(x, eta_1d_scaled(x * scale, k) * scale) for x in xs]
        pts = [p for p in pts if p[1] >= axes.c2p(0, 0)[1] - 1]
        from manim import VMobject
        curve = VMobject(color=color, stroke_width=width)
        curve.set_points_smoothly(pts)
        return curve

    def diagram_mollifier_sketch(self):
        axes = self._eta_axes(0.62)
        xs = np.linspace(-1.5, 1.5, 400)
        peak = 1.0
        from manim import VMobject
        pts = [axes.c2p(x, eta_1d(x)) for x in xs]
        curve = VMobject(color=MINT, stroke_width=3.8)
        curve.set_points_smoothly(pts)
        self.add(axes)
        self.cue(0, 0.3)
        self.play(Create(curve), run_time=1.4)
        support = Line(axes.c2p(-1, -0.045), axes.c2p(1, -0.045), color=GOLD, stroke_width=4)
        self.play(Create(support), run_time=0.6)
        sup_label = words("支集", role="note").next_to(support, DOWN, buff=0.16)
        self.play(FadeIn(sup_label), run_time=0.4)
        self.cue(1, 0.4)
        tags = VGroup(words("光滑", role="label", color=MINT), words("非负", role="note"), words("支集紧", role="emphasis"))
        tags.arrange(RIGHT, buff=0.7).move_to(UP * 1.74)
        self.play(FadeIn(tags, shift=DOWN * 0.12), run_time=0.6)

    def diagram_exp_flat(self):
        """Log-scale race: e^{-1/t} dives far below any polynomial as t -> 0+."""
        axes = Axes(
            x_range=[0.05, 1.0, 0.25], y_range=[-8, 0, 2],
            x_length=7.6, y_length=3.4, tips=False,
            axis_config={"color": LINE, "stroke_width": 2, "include_ticks": True, "tick_size": 0.05},
        ).move_to(DOWN * 0.42)
        xs = np.linspace(0.05, 1.0, 420)

        def log_curve(fn, color, width=3.4):
            points = [axes.c2p(t, math.log10(max(fn(t), 1e-12))) for t in xs]
            vm = VMobject(color=color, stroke_width=width)
            vm.set_points_smoothly(points)
            return vm

        exp_curve = log_curve(lambda t: math.exp(-1 / t), MINT)
        poly_curve = log_curve(lambda t: t ** 3, CORAL)
        self.add(axes)

        # log-scale tick labels, so the dive is readable as orders of magnitude
        for exponent in (0, -2, -4, -6, -8):
            tick = formula(rf"10^{{{exponent}}}", role="formula_tag")
            tick.next_to(axes.c2p(0.05, exponent), LEFT, buff=0.12)
            self.add(tick)

        label_exp = formula(r"e^{-1/t}", role="formula").move_to(UP * 1.72 + LEFT * 2.1)
        label_poly = formula(r"t^{3}", role="formula").move_to(UP * 1.72 + RIGHT * 1.1)
        self.play(Write(label_exp), run_time=0.5)
        self.play(Create(exp_curve), run_time=1.3)
        self.cue(1, 0.35)
        self.play(Write(label_poly), Create(poly_curve), run_time=0.9)
        axis_tag = formula(r"t", role="formula_tag").next_to(axes.c2p(1.0, 0), RIGHT, buff=0.12)
        self.play(FadeIn(axis_tag), run_time=0.4)

    def diagram_mollifier_piecewise(self):
        """The definition as one real cases expression, centred and large."""
        self.cue(0, 0.10)
        definition = formula(
            r"\eta(x) \; := \; \begin{cases}"
            r" c \cdot e^{\frac{1}{\|x\|^{2}-1}}, & \|x\| < 1 \\[10pt]"
            r" 0, & \|x\| \ge 1"
            r" \end{cases}",
            role="statement",
        ).move_to(UP * 0.75)
        if definition.width > 11.2:
            definition.scale_to_fit_width(11.2)
        self.play(Write(definition), run_time=1.4)
        self.cue(1, 0.30)
        note = words("分母在边界内为负，指数把函数压向零", role="note").move_to(DOWN * 1.45)
        self.play(FadeIn(note, shift=UP * 0.1), run_time=0.5)
        tags = VGroup(formula(r"C^{\infty}", role="formula_tag"),
                     words("支集紧", role="note"))
        tags.arrange(RIGHT, buff=0.8).move_to(DOWN * 2.5)
        self.play(FadeIn(tags), run_time=0.4)

    def diagram_normalize(self):
        """Area under the bump equals one."""
        axes = self._eta_axes(0.62)
        from manim import VMobject
        xs = np.linspace(-1.5, 1.5, 400)
        curve = VMobject(color=MINT, stroke_width=3.8)
        curve.set_points_smoothly([axes.c2p(x, eta_1d(x)) for x in xs])
        self.add(axes, curve)
        self.cue(0, 0.2)
        fill = area_under(axes, eta_1d, -1, 1, GOLD, 0.18)
        self.play(FadeIn(fill), run_time=0.9)
        self.add(axes)
        self.cue(1, 0.12)
        label = formula(r"\int_{\mathbb{R}^n} \eta(x)\, dx \; = \; 1", role="formula").move_to(UP * 1.66)
        self.play(Write(label), run_time=0.95)

    # ── 3 Dirac sequence ──────────────────────────────────────────────────
    def diagram_dirac_scale(self):
        axes = self._eta_axes(3.0, x_len=11.4, y_len=3.6)
        from manim import VMobject

        def curve(k, color, width=3.4):
            xs = np.linspace(-1.55, 1.55, 500)
            pts = [axes.c2p(x, k * eta_1d(k * x)) for x in xs]
            vm = VMobject(color=color, stroke_width=width)
            vm.set_points_smoothly(pts)
            return vm

        self.add(axes)
        base = curve(1, CORAL)
        self.cue(0, 0.2)
        self.play(Create(base), run_time=1.1)
        label = formula(r"\delta_k(x) = k^{\,n}\,\eta(kx)", role="formula").move_to(UP * 1.9)
        self.play(Write(label), run_time=0.8)
        self.cue(1, 0.2)
        for k in (2, 4, 8):
            nxt = curve(k, CORAL)
            self.play(Transform(base, nxt), run_time=1.0)

    def _scaled_bump(self, axes, k, color=CORAL, width=4.2):
        from manim import VMobject
        xs = np.linspace(-1.55, 1.55, 700)
        vm = VMobject(color=color, stroke_width=width)
        vm.set_points_smoothly([axes.c2p(x, k * eta_1d(k * x)) for x in xs])
        return vm

    def diagram_dirac_shrink(self):
        """The picture to remember: as k grows the same bump gets narrower and taller.

        One object, transformed in place. It is not a new drawing for each k, so
        the viewer sees that only the scale changes, and the colour stays the one
        delta_k wears in every formula.
        """
        # The axis is sized to the tallest state (k = 10 peaks at 10/e), so the
        # bump at k = 3 still has a visible height and the picture is not flat.
        axes = self._eta_axes(4.0, x_len=11.4, y_len=3.8)
        self.add(axes)

        def label(k):
            # Above the peak, with its left edge clear of the axis: the axis
            # then does not run through the text and the curve stays below it.
            tag = formula(rf"k = {k}", role="formula_tag", color=CORAL)
            return tag.next_to(axes.c2p(0, min(k / math.e, 3.45)), UP, buff=0.1).shift(
                RIGHT * (0.2 + tag.width / 2))

        current = self._scaled_bump(axes, 3)
        tag = label(3)
        self.cue(0, 0.25)
        self.play(Create(current), Write(tag), run_time=1.2)
        for k in (10,):
            self.cue(0, 0.62)
            target = self._scaled_bump(axes, k)
            new_tag = label(k)
            self.play(Transform(current, target), Transform(tag, new_tag), run_time=1.4)

    def diagram_dirac_intro(self):
        rows = (
            (r"\delta_k \ge 0", "非负", MINT),
            (r"\int_{\mathbb{R}^n} \delta_k \, dx = 1", "归一", GOLD),
            (r"\lim_{k \to \infty} \int_{B_\varepsilon^c} \delta_k \, dx = 0", "质量集中在原点", CORAL),
        )
        group = VGroup()
        for index, (source, label, color) in enumerate(rows):
            row = VGroup(
                formula(source),
                words(label, role="note"),
            ).arrange(RIGHT, buff=1.6)
            group.add(row)
        group.arrange(DOWN, buff=0.62).move_to(UP * 0.22)
        for index, row in enumerate(group):
            self.cue(0, 0.22 + index * 0.24)
            self.play(Write(row[0]), FadeIn(row[1], shift=LEFT * 0.12), run_time=0.72)
        note = words("三条合起来：质量不断向原点集中", role="note").move_to(DOWN * 2.84)
        self.play(FadeIn(note), run_time=0.5)

    # ── 4 three properties ─────────────────────────────────────────────────
    def diagram_dirac_prop1(self):
        axes = self._eta_axes(0.62)
        from manim import VMobject
        xs = np.linspace(-1.5, 1.5, 400)
        curve = VMobject(color=MINT, stroke_width=3.6)
        curve.set_points_smoothly([axes.c2p(x, eta_1d(x)) for x in xs])
        self.add(axes, curve)
        area = area_under(axes, lambda x: eta_1d(x), -1.5, 1.5, MINT, 0.13)
        self.add(area)
        self.cue(0, 0.22)
        label = formula(r"\delta_k \ge 0", role="statement").move_to(UP * 1.72)
        self.play(Write(label), run_time=0.85)
        self.cue(1, 0.3)
        note = words("绝对值可以直接去掉", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note, shift=UP * 0.1), run_time=0.55)

    def diagram_dirac_prop2(self):
        axes = self._eta_axes(0.62)
        from manim import VMobject
        xs = np.linspace(-1.5, 1.5, 400)
        curve = VMobject(color=CORAL, stroke_width=3.6)
        curve.set_points_smoothly([axes.c2p(x, eta_1d(x)) for x in xs])
        self.add(axes, curve)
        self.cue(0, 0.2)
        area = area_under(axes, eta_1d, -1, 1, GOLD, 0.18)
        self.play(FadeIn(area), run_time=0.8)
        self.add(axes)
        label = formula(r"\int_{\mathbb{R}^n} \delta_k \, dx = 1", role="formula").move_to(UP * 1.72)
        self.play(Write(label), run_time=0.85)
        self.cue(1, 0.35)
        note = words("权重总和恰好是一", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_dirac_prop3(self):
        """Shrink the support until it sits inside a fixed epsilon ball."""
        axes = self._eta_axes(4.5, x_len=11.4, y_len=3.6)
        from manim import VMobject

        def curve(k, color, width=3.4):
            xs = np.linspace(-1.55, 1.55, 500)
            vm = VMobject(color=color, stroke_width=width)
            vm.set_points_smoothly([axes.c2p(x, k * eta_1d(k * x)) for x in xs])
            return vm

        ball = VGroup(
            Line(axes.c2p(-0.55, 0), axes.c2p(0.55, 0), color=BLUE, stroke_width=4),
            formula(r"B_{\varepsilon}", role="formula_small").next_to(axes.c2p(0.55, 0), UP, buff=0.16),
        )
        self.add(axes, ball)
        self.cue(0, 0.25)
        label = formula(r"\lim_{k \to \infty} \int_{B_\varepsilon^c} \delta_k \, dx = 0", role="formula").move_to(UP * 1.86)
        self.play(Write(label), run_time=0.85)
        current = curve(1, CORAL)
        self.play(Create(current), run_time=0.8)
        self.cue(1, 0.28)
        for k in (3, 8):
            nxt = curve(k, CORAL)
            self.play(Transform(current, nxt), run_time=0.9)
        note = words("质量几乎全部落在小球里", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    # ── 5 theorem ──────────────────────────────────────────────────────────
    def diagram_supnorm(self):
        """A bounded function on a compact set, with its sup marked."""
        axes = Axes(x_range=[-3.4, 3.4, 1], y_range=[-1.2, 1.6, 1], x_length=8.6, y_length=3.4,
                    tips=False,
                    axis_config={"color": LINE, "stroke_width": 2, "include_ticks": False},
                    ).move_to(DOWN * 0.5)
        xs = np.linspace(-3.0, 3.0, 400)
        ys = 0.72 * np.sin(1.7 * xs + 0.4) + 0.18 * np.cos(5.1 * xs)
        from manim import VMobject
        curve = VMobject(color=BLUE, stroke_width=3.4)
        curve.set_points_smoothly([axes.c2p(x, y) for x, y in zip(xs, ys)])
        band = Line(axes.c2p(-3.2, 1.0), axes.c2p(3.2, 1.0), color=GOLD, stroke_width=2)
        band.set_dash(0.12)
        self.add(axes)
        self.cue(0, 0.2)
        self.play(Create(curve), run_time=1.1)
        self.play(Create(band), run_time=0.5)
        label = formula(r"\| h \|_{\infty,A}", role="statement").move_to(UP * 2.0)
        self.play(Write(label), run_time=0.8)
        sub = formula(r"= \ \sup_{x \in A} |h(x)|", role="formula_small", color=MUTED).move_to(UP * 1.05)
        self.play(Write(sub), run_time=0.8)
        self.cue(1, 0.4)
        note = words("取 A 上函数值的上确界", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_theorem(self):
        # CJK cannot go inside \text{} (pdflatex), so the Chinese qualifier is a
        # separate Text object laid out next to the formula.
        top = VGroup(
            formula(r"f \in C(\mathbb{R}^n), \quad A \subset \mathbb{R}^n", role="formula"),
            words("（紧集）", role="label", color=BLUE),
        ).arrange(RIGHT, buff=0.24).move_to(UP * 1.86)
        arrow = Arrow(UP * 1.24, UP * 0.86, color=MUTED, stroke_width=3)
        claim = formula(r"\forall \varepsilon > 0 \ \ \exists \, g \in C^{\infty}: \ \ \| f - g \|_{\infty,A} < \varepsilon", role="statement").move_to(UP * 0.5)
        self.play(Write(top), run_time=0.7)
        self.play(GrowArrow(arrow), run_time=0.4)
        self.cue(0, 0.3)
        self.play(Write(claim), run_time=1.2)
        self.cue(1, 0.15)
        concrete = formula(r"g \;=\; \delta_k * f", role="formula").move_to(DOWN * 0.92)
        note = words("卷积保持光滑性，所以 g 无穷次可微", role="note").move_to(DOWN * 2.12)
        self.play(Write(concrete), run_time=0.7)
        self.play(FadeIn(note, shift=UP * 0.1), run_time=0.5)
        sup_note = words("注意：必须限制在紧集上", role="warning").move_to(DOWN * 2.98)
        self.cue(1, 0.6)
        self.play(FadeIn(sup_note), run_time=0.5)

    # ── 6 proof ────────────────────────────────────────────────────────────
    def _proof_head(self, text, color=None):
        head = formula(text, role="statement", color=color).move_to(UP * 1.92)
        self.play(Write(head), run_time=0.7)
        return head

    def diagram_proof_setup(self):
        head = self._proof_head(r"\varepsilon > 0, \quad A \subset \mathbb{R}^n \ \text{compact}")
        self.cue(1, 0.2)
        target = formula(r"\| f - \delta_k * f \|_{\infty,A} \ \le \ \varepsilon", role="formula_small").move_to(UP * 0.9)
        self.play(Write(target), run_time=0.9)
        goal = words("目标：找到足够大的 k", role="note").move_to(UP * 0.28)
        self.play(FadeIn(goal), run_time=0.4)
        note = words("目标是让误差不超过任意给定的 ε", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_uniform_cont(self):
        """Two points within delta; outputs within epsilon."""
        axes = Axes(x_range=[-3.2, 3.2, 1], y_range=[-1.2, 1.4, 1], x_length=8.2, y_length=3.0,
                    tips=False,
                    axis_config={"color": LINE, "stroke_width": 2, "include_ticks": False},
                    ).move_to(DOWN * 0.62)
        xs = np.linspace(-2.8, 2.8, 400)
        ys = 0.55 * np.sin(1.8 * xs) + 0.22 * np.cos(4.3 * xs + 0.3)
        from manim import VMobject
        curve = VMobject(color=BLUE, stroke_width=3.2)
        curve.set_points_smoothly([axes.c2p(x, y) for x, y in zip(xs, ys)])
        self.add(axes)
        self.cue(0, 0.25)
        self.play(Create(curve), run_time=1.0)
        x1, x2 = -0.45, 0.45
        y1 = float(np.interp(x1, xs, ys)); y2 = float(np.interp(x2, xs, ys))
        p1 = Dot(axes.c2p(x1, y1), radius=0.075, color=MINT)
        p2 = Dot(axes.c2p(x2, y2), radius=0.075, color=MINT)
        brace = Line(axes.c2p(x1, -1.05), axes.c2p(x2, -1.05), color=GOLD, stroke_width=3)
        d_label = formula(r"\delta", role="formula_small").next_to(brace, DOWN, buff=0.14)
        self.play(FadeIn(p1), FadeIn(p2), Create(brace), FadeIn(d_label), run_time=0.7)
        self.cue(1, 0.3)
        rule = formula(r"|x - \tilde{x}| < \delta \ \Longrightarrow\ |f(x) - f(\tilde{x})| < \varepsilon", role="formula_small").move_to(UP * 1.98)
        self.play(Write(rule), run_time=1.0)
        note = words("δ 与 x 无关：这就是一致连续", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_proof_conv(self):
        head = self._proof_head(r"f(x) - (\delta_k * f)(x)")
        self.cue(1, 0.28)
        body = formula(r"= \, f(x) \, - \int_{\mathbb{R}^n} \delta_k(y)\, f(x-y) \, dy", role="formula_small").move_to(UP * 0.82)
        self.play(Write(body), run_time=1.1)
        note = words("卷积就是以 δ 为权的加权平均", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_proof_merge(self):
        head = self._proof_head(r"f(x) = \int_{\mathbb{R}^n} \delta_k(y)\, f(x) \, dy")
        self.cue(1, 0.3)
        merged = formula(r"f(x) - (\delta_k * f)(x) = \int_{\mathbb{R}^n} \delta_k(y)\,\bigl[\, f(x) - f(x-y) \,\bigr] \, dy", role="formula_small").move_to(UP * 0.74)
        self.play(Write(merged), run_time=1.3)
        note = formula(r"\int \delta_k \, dx = 1", role="formula_small").move_to(DOWN * 2.98)
        self.play(FadeIn(note, shift=UP * 0.1), run_time=0.55)
        reason = words("这一步用到归一化", role="note").move_to(DOWN * 2.30)
        self.play(FadeIn(reason), run_time=0.4)

    def diagram_proof_triangle(self):
        head = self._proof_head(r"\bigl| f(x) - (\delta_k * f)(x) \bigr|")
        self.cue(1, 0.25)
        line = formula(r"\le \int_{\mathbb{R}^n} \delta_k(y) \, \bigl| f(x) - f(x-y) \bigr| \, dy", role="formula_small").move_to(UP * 0.72)
        self.play(Write(line), run_time=1.2)
        note = formula(r"\delta_k \ge 0 \ \Longrightarrow\ |\delta_k| = \delta_k", role="formula_tag").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_proof_split(self):
        head = self._proof_head(r"\int_{\mathbb{R}^n} = \int_{B_\delta} + \int_{B_\delta^c}")
        self.cue(1, 0.32)
        inside = formula(r"\int_{B_\delta} \le \varepsilon", role="formula").move_to(LEFT * 3.2 + DOWN * 0.72)
        outside = formula(r"\int_{B_\delta^c} = \ ?", role="formula").move_to(RIGHT * 3.2 + DOWN * 0.72)
        self.play(Write(inside), run_time=0.7)
        self.play(Write(outside), run_time=0.7)
        note = words("球内用一致连续性，球外要另想办法", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_proof_vanish(self):
        head = self._proof_head(r"\operatorname{supp} \delta_k \subset B_{1/k}(0)")
        self.cue(1, 0.3)
        pick = formula(r"k > \tfrac{1}{\delta} \ \Longrightarrow\ \int_{B_\delta^c} \delta_k \, |f(x) - f(x-y)| \, dy = 0", role="formula_tag").move_to(UP * 0.66)
        self.play(Write(pick), run_time=1.2)
        note = words("支集整个落进球内，球外积分恒为零", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_proof_finish(self):
        head = self._proof_head(r"\| f - \delta_k * f \|_{\infty,A} \le \varepsilon")
        self.cue(1, 0.3)
        line = formula(r"\forall \varepsilon > 0 \ \Longrightarrow\ \| f - \delta_k * f \|_{\infty,A} \to 0", role="formula_small").move_to(UP * 0.72)
        self.play(Write(line), run_time=1.0)
        done = SurroundingRectangle(head, buff=0.22, color=MINT, corner_radius=0.12, stroke_width=3)
        self.play(Create(done), run_time=0.6)
        note = words("证毕", role="statement", color=MINT).move_to(DOWN * 2.2)
        self.play(Write(note), run_time=0.6)

    # ── fallback ──────────────────────────────────────────────────────────
    def diagram_checklist(self):
        """A reusable summary card: each row appears on its own cue.

        The rows live in the shot spec (`visual.rows`), so the same handler can
        close a chapter in any later lesson without new scene code.
        """
        rows = self.shot.get("visual", {}).get("rows", [])
        group = VGroup()
        for index, row in enumerate(rows):
            mark = Dot(radius=0.055, color=MINT)
            expr = formula(row["tex"], color=row.get("color"))
            label = words(row["label"], role="note")
            line = VGroup(mark, expr, label).arrange(RIGHT, buff=0.26)
            group.add(line)
        group.arrange(DOWN, aligned_edge=LEFT, buff=0.46).move_to(DOWN * 0.15)
        # One row per beat of the narration, written slowly enough to read.
        speech = sum(cue["frames"] for cue in self.shot.get("cue_timing", [])) / config.frame_rate
        # The first row is written as the page appears: a list that waits for a
        # point in the narration opens on an empty board (see EMPTY_FIRST).
        first, rest = 0.25, max(speech - 1.0, 0.4)
        for index, line in enumerate(group):
            target = first + rest * index / max(len(group) - 1, 1)
            frames = math.floor((target - self.renderer.time) * config.frame_rate + 1e-7)
            if frames >= 1:
                self.wait(frames / config.frame_rate)
            self.play(FadeIn(line, shift=RIGHT * 0.12), run_time=0.85)
            self.wait(0.25)

    def diagram_conv_average(self):
        """Convolution as a moving weighted average: the bump slides, the curve smooths."""
        axes = Axes(x_range=[-3.6, 3.6, 1], y_range=[-1.1, 1.5, 1], x_length=9.2, y_length=3.4,
                    tips=False,
                    axis_config={"color": LINE, "stroke_width": 2, "include_ticks": False},
                    ).move_to(DOWN * 0.62)
        xs = np.linspace(-3.3, 3.3, 400)
        rough = 0.62 * np.sin(2.9 * xs) + 0.2 * np.cos(7.3 * xs) + 0.1 * np.sign(np.sin(1.3 * xs))
        # The rough curve is dimmed so the smoothed one reads as the result, not a twin.
        curve = VMobject(color=BLUE, stroke_width=2.8).set_stroke(opacity=0.55)
        curve.set_points_smoothly([axes.c2p(x, y) for x, y in zip(xs, rough)])
        smooth = VMobject(color=GOLD, stroke_width=4.4)
        smooth.set_points_smoothly([axes.c2p(x, 0.42 * np.sin(2.9 * x) + 0.06 * np.cos(7.3 * x))
                                    for x in xs])
        self.add(axes)
        self.cue(0, 0.2)
        self.play(Create(curve), run_time=1.2)
        label_f = formula(r"f", role="formula").next_to(curve, UP, buff=0.1).shift(RIGHT * 3.4)
        self.play(Write(label_f), run_time=0.4)
        bump = VMobject(color=CORAL, stroke_width=3).set_fill(CORAL, opacity=0.45)
        bx = np.linspace(-0.5, 0.5, 80)
        bump.set_points_smoothly([axes.c2p(x, 0.42 * math.exp(-1.0 / max(1e-9, 1 - (2 * x) ** 2)))
                                  for x in bx] + [axes.c2p(0.5, 0), axes.c2p(-0.5, 0)])
        bump.move_to(axes.c2p(-2.2, 0.9))
        self.cue(1, 0.25)
        self.play(FadeIn(bump), run_time=0.6)
        kernel = formula(r"\delta_k", role="formula_small").next_to(bump, UP, buff=0.06)
        self.play(Write(kernel), run_time=0.4)
        self.cue(1, 0.6)
        for _ in range(3):
            self.play(bump.animate(rate_func=lambda t: t).shift(RIGHT * 1.5),
                      kernel.animate.shift(RIGHT * 1.5), run_time=0.9)
        self.cue(2, 0.3)
        self.play(Create(smooth), run_time=1.4)
        out = formula(r"(\delta_k * f)(x)", role="formula").move_to(UP * 1.62)
        self.play(Write(out), run_time=0.8)
        note = words("每一点都换成邻近函数值的加权平均", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def diagram_why_compact(self):
        """Bounded on a compact set, unbounded on the whole line: why A must be compact."""
        left = Axes(x_range=[-2.6, 2.6, 1], y_range=[-1.2, 1.7, 1], x_length=4.6, y_length=2.9,
                    tips=False, axis_config={"color": LINE, "stroke_width": 2, "include_ticks": False},
                    ).move_to(LEFT * 3.35 + DOWN * 0.75)
        right = Axes(x_range=[-2.6, 2.6, 1], y_range=[-1.2, 1.7, 1], x_length=4.6, y_length=2.9,
                     tips=False, axis_config={"color": LINE, "stroke_width": 2, "include_ticks": False},
                     ).move_to(RIGHT * 3.35 + DOWN * 0.75)
        xs = np.linspace(-2.4, 2.4, 300)
        bounded = VMobject(color=BLUE, stroke_width=3.0)
        bounded.set_points_smoothly([left.c2p(x, 0.8 * math.sin(1.9 * x + 0.3)) for x in xs])
        band_l = Line(left.c2p(-2.5, 0.82), left.c2p(2.5, 0.82), color=GOLD, stroke_width=2).set_dash(0.12)
        band_r = Line(right.c2p(-2.5, 1.05), right.c2p(2.5, 1.05), color=CORAL, stroke_width=2).set_dash(0.12)
        line = VMobject(color=BLUE, stroke_width=3.0)
        line.set_points_as_corners([right.c2p(x, 0.42 * x) for x in xs])
        self.add(left, right)
        self.play(Create(bounded), run_time=1.0)
        head_l = words("A 紧", role="label", color=MINT).move_to(LEFT * 3.35 + UP * 1.28)
        head_r = words("A = ℝ", role="warning").move_to(RIGHT * 3.35 + UP * 1.28)
        self.play(FadeIn(head_l), run_time=0.4)
        self.cue(1, 0.25)
        self.play(Create(band_l), run_time=0.5)
        sup_l = formula(r"\| f \|_{\infty,A} < \infty", role="formula_small").move_to(LEFT * 3.35 + UP * 0.72)
        self.play(Write(sup_l), run_time=0.8)
        self.cue(1, 0.55)
        self.play(Create(line), run_time=0.9)
        self.play(FadeIn(head_r), run_time=0.4)
        sup_r = formula(r"\| f \|_{\infty,\mathbb{R}} = \infty", role="formula_small").move_to(RIGHT * 3.35 + UP * 0.72)
        self.play(Write(sup_r), run_time=0.8)
        self.cue(2, 0.3)
        note = words("全空间上一致范数可能根本不存在，所以定理必须限制在紧集上", role="note").move_to(DOWN * 2.98)
        self.play(FadeIn(note), run_time=0.5)

    def steps(self):
        items = self.board["items"]
        for index, item in enumerate(items):
            cue = min(index, len(self.shot["cue_timing"]) - 1)
            self.cue(cue, 0.15 if index == cue else 0.53)
            expression = words(item, role="statement" if len(items) < 3 else "formula",
                                color=(MINT, GOLD, BLUE)[index % 3], math=True)
            expression.move_to(UP * ((len(items) - 1) / 2 - index) * 1.4)
            self.play(Write(expression), run_time=0.7)



class Mollifier3D(ThreeDScene):
    """Rotating bump for the higher-dimensional mollifier.

    A separate class because ThreeDScene owns the camera; the frame decoration is
    drawn on top of the 3D render with fixed orientation.
    """

    def construct(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.board = self.shot["course_board"]
        self.camera.background_color = PAPER
        self.cues = self.shot["cue_timing"]

        from manim import Surface

        axes = ThreeDAxes(
            x_range=[-1.5, 1.5, 1], y_range=[-1.5, 1.5, 1], z_range=[0, 1, 0.5],
            x_length=5.0, y_length=5.0, z_length=2.2,
            axis_config={"color": LINE, "stroke_width": 2, "include_ticks": False},
        )

        def bump(u, v):
            d = math.hypot(u, v)
            # eta_1d peaks at e^{-1} ≈ 0.37, so lift it to a visible height.
            return (u, v, 2.6 * eta_1d(d))

        surface = Surface(
            bump, u_range=[-1.35, 1.35], v_range=[-1.35, 1.35], resolution=(20, 20),
            fill_opacity=0.72, checkerboard_colors=[MINT, _tokens.MINT_DEEP],
            stroke_width=0.7, stroke_color=LINE,
        )
        # The base of the bump lies in the axes' xy-plane (z = 0) and its centre is
        # the origin, so the x and y axes run along the base and the z-axis goes
        # through the centre and the apex. Do not shift the surface off the axes.
        self.set_camera_orientation(phi=70 * DEGREES, theta=-44 * DEGREES, zoom=1.7)
        self.add(axes)

        # Frame decoration must stay in the screen plane while the camera moves.
        frame = self.frame_decoration()
        self.add_fixed_in_frame_mobjects(frame)
        self.wait(max(min(self.hold(0, 0.28), 0.2), 1 / config.frame_rate))   # opens on the bump, see cue()
        self.play(Create(surface), run_time=1.5)
        # The formula sits in the left column, clear of the axes' tips, which sweep
        # around the origin while the camera rotates.
        label = formula(r"\eta : \mathbb{R}^n \to \mathbb{R}", role="formula")
        label.move_to([-config.frame_width / 2 + _tokens.HEADER["inset"] + label.width / 2, 0.9, 0])
        self.add_fixed_in_frame_mobjects(label)
        self.play(Write(label), run_time=0.7)
        self.wait(max(self.hold(1, 0.30), 1 / config.frame_rate))
        self.begin_ambient_camera_rotation(rate=0.16)
        self.wait(max(1.0, self.shot["frames"] / config.frame_rate - self.renderer.time - 0.2))
        self.stop_ambient_camera_rotation()

    def hold(self, index, offset):
        """Seconds to wait until a cue's offset point, measured from renderer time."""
        if index >= len(self.cues):
            return 0.0
        cue = self.cues[index]
        target = (cue["from"] + cue["frames"] * offset) / config.frame_rate
        return max(0.0, target - self.renderer.time)

    def frame_decoration(self):
        fh = config.frame_height
        chrome = header(self.board["chapter"], self.shot["headline"],
                        self.board["part"], self.board["total"], self.shot.get("progress"))
        chrome.is_chrome = True
        return chrome
