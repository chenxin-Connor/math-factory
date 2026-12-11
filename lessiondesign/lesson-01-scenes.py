"""Original mathematical diagrams for lesson one."""
import json
import os
import subprocess
from pathlib import Path

from manim import (
    Circle, Create, DOWN, FadeIn, LEFT, Line, RIGHT, RoundedRectangle, Scene,
    Square, Star, Text, Triangle, UP, VGroup,
)

INK = "#143630"
TEAL = "#048272"
GOLD = "#ad6231"
MUTED = "#617770"
def _available(*candidates):
    """Pick the first font family that fontconfig actually has installed."""
    for family in candidates:
        found = subprocess.run(
            ["fc-match", "-f", "%{family}", family],
            capture_output=True, text=True,
        ).stdout.split(",")[0].strip()
        if found == family:
            return family
    return candidates[-1]


FONT = _available("PingFang SC", "Noto Sans CJK SC", "Noto Sans")
MATH = _available("STIX Two Math", "DejaVu Sans")


def label(value, size=49, color=INK, math=False):
    return Text(value, font=MATH if math else FONT, font_size=size, color=color)


def token(value, color=TEAL):
    ring = Circle(radius=0.54, stroke_width=3.5, color=color).set_fill(color, opacity=0.10)
    return VGroup(ring, label(value, 40, color, math=True).move_to(ring))


class SetDiagram(Scene):
    def construct(self):
        shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.camera.background_color = "#eef3e9"
        diagram = shot["visual"]["diagram"]
        if diagram in {"group", "member", "nonmember"}:
            self.membership(diagram)
        elif diagram in {"reorder", "same"}:
            self.reorder(diagram == "same")
        elif diagram in {"empty", "emptyzero"}:
            self.empty(diagram == "emptyzero")
        elif diagram in {"natural", "zero", "integer"}:
            self.number_line(diagram)
        else:
            self.predicate(diagram == "substitute")

    def membership(self, diagram):
        region = RoundedRectangle(width=8.1, height=3.0, corner_radius=0.44, color=TEAL,
                                  stroke_width=4).set_fill("#fcfbf6", opacity=0.7)
        region.shift(LEFT * 1.65 + UP * 0.12)
        name = label("M", 40, TEAL, math=True).next_to(region, UP, buff=0.2).align_to(region, LEFT)
        base = [
            Circle(radius=0.41),
            Triangle().scale(0.53),
            Square(side_length=0.74),
        ]
        for figure in base:
            figure.set_fill(TEAL, opacity=0.65).set_stroke(TEAL, width=3)
        row = VGroup(*base).arrange(RIGHT, buff=1.18).move_to(region)
        captions = VGroup(*(label(word, 28, MUTED).next_to(obj, DOWN, buff=0.2)
                            for word, obj in zip(("圆", "三角形", "正方形"), row)))
        inside = VGroup(region, name, row, captions)
        self.add(inside)
        if diagram == "group":
            note = label("三个对象组成集合 M", 37, TEAL).move_to(DOWN * 2.2)
            self.play(FadeIn(note, shift=UP * 0.13), run_time=0.52)
        elif diagram == "member":
            focus = Circle(radius=0.68, color=GOLD, stroke_width=5).move_to(row[0])
            answer = VGroup(label("圆", 44, TEAL), label("∈ M", 53, TEAL, math=True))
            answer.arrange(RIGHT, buff=0.32).move_to(DOWN * 2.32)
            self.play(Create(focus), FadeIn(answer, shift=UP * 0.15), run_time=0.55)
        else:
            star = Star(n=5, outer_radius=0.55, color=GOLD).set_fill(GOLD, opacity=0.75)
            star.move_to(RIGHT * 4.28 + UP * 0.12)
            outside = label("五角星", 29, GOLD).next_to(star, DOWN, buff=0.2)
            answer = VGroup(label("五角星", 43, GOLD), label("∉ M", 53, INK, math=True))
            answer.arrange(RIGHT, buff=0.32).move_to(DOWN * 2.32)
            self.play(FadeIn(VGroup(star, outside, answer), shift=UP * 0.14), run_time=0.56)

    def reorder(self, result):
        values = VGroup(*(token(value) for value in ("2", "5", "6"))).arrange(RIGHT, buff=1.06)
        values.shift(UP * 0.73)
        self.add(values)
        if result:
            formula = label("{2, 5, 6} = {6, 2, 5}", 49, TEAL, math=True).move_to(DOWN * 1.48)
            self.play(FadeIn(formula, shift=UP * 0.2), run_time=0.55)
            return
        original = [item.get_center() for item in values]
        self.play(values[2].animate(path_arc=-0.65).move_to(original[0]),
                  values[0].animate.move_to(original[1]),
                  values[1].animate.move_to(original[2]), run_time=0.9)
        note = label("顺序变了，成员没变", 40, TEAL).move_to(DOWN * 1.45)
        self.play(FadeIn(note), run_time=0.35)

    def empty(self, compare):
        frames = VGroup(*(RoundedRectangle(width=4.0, height=2.65, corner_radius=0.4, color=TEAL,
                                           stroke_width=4).set_fill("#fcfbf6", opacity=0.7)
                          for _ in range(2 if compare else 1))).arrange(RIGHT, buff=1.0).shift(UP * 0.45)
        self.add(frames)
        self.add(label("∅" if compare else "∅  =  {}", 53, TEAL, math=True).next_to(frames[0], DOWN, buff=0.4))
        if compare:
            self.add(label("{0}", 53, TEAL, math=True).next_to(frames[1], DOWN, buff=0.4))
            self.play(FadeIn(token("0").move_to(frames[1]), shift=UP * 0.22), run_time=0.58)
        else:
            self.play(FadeIn(label("0 个元素", 44, MUTED).move_to(frames[0])), run_time=0.52)

    def number_line(self, kind):
        low = -4 if kind == "integer" else 0
        high = 4 if kind == "integer" else 6
        start = 1 if kind == "natural" else low
        axis = Line(LEFT * 5.7, RIGHT * 5.7, color=MUTED, stroke_width=3).add_tip(tip_length=0.25)
        if kind == "integer":
            axis.add_tip(tip_length=0.25, at_start=True)
        ticks = VGroup()
        active = VGroup()
        for index, value in enumerate(range(low, high + 1)):
            point = LEFT * 5.07 + RIGHT * (10.14 * index / (high-low))
            ticks.add(Line(point + DOWN * 0.115, point + UP * 0.115, color=MUTED, stroke_width=2))
            ticks.add(label(str(value).replace("-", "−"), 29, TEAL if value >= start else MUTED,
                            math=True).move_to(point + DOWN * 0.58))
            if value >= start:
                active.add(Circle(radius=0.13, color=TEAL).set_fill(TEAL, opacity=1).move_to(point))
        formula = {"natural":"ℕ = {1, 2, 3, …}", "zero":"ℕ₀ = {0, 1, 2, …}", "integer":"ℤ = {…, −2, −1, 0, 1, 2, …}"}[kind]
        self.add(axis, ticks, label(formula, 47, TEAL, math=True).move_to(UP * 1.9))
        self.play(FadeIn(active, shift=UP * 0.12), run_time=0.56)

    def predicate(self, substitute):
        rule = label("x ∈ ℕ", 65, TEAL, math=True).move_to(UP * 1.68)
        self.add(rule)
        if substitute:
            first = VGroup(label("3 ∈ ℕ", 48, TEAL, math=True), label("真", 42, TEAL)).arrange(RIGHT, buff=1.0)
            second = VGroup(label("−1 ∈ ℕ", 48, INK, math=True), label("假", 42, GOLD)).arrange(RIGHT, buff=1.0)
            results = VGroup(first, second).arrange(DOWN, buff=0.57, aligned_edge=LEFT).move_to(DOWN * 0.67)
            self.play(FadeIn(results, shift=UP * 0.12), run_time=0.65)
        else:
            prompt = label("先选 x，再判断真假", 45, INK).move_to(DOWN * 0.65)
            self.play(FadeIn(prompt, shift=UP * 0.14), run_time=0.6)
