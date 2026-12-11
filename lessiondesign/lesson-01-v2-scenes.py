"""Full-frame, narration-cued Manim scenes for Sets, lesson one."""
import json
import math
import os
import subprocess
from pathlib import Path

from manim import (
    Arrow, Circle, Create, DashedLine, Dot, DOWN, FadeIn, FadeOut, GrowArrow,
    Indicate, LEFT, Line, RIGHT, RoundedRectangle, Scene,
    Square, Star, SurroundingRectangle, Text, Transform, Triangle, UP, VGroup, Write, config,
)

PAPER = "#0b1626"
FIELD = "#122239"
PANEL = "#0f1e32"
LINE = "#2b4664"
RULE = "#1d3550"
INK = "#f2f6fb"
MUTED = "#9fb3c8"
DIM = "#6b8199"
MINT = "#5ee6c0"
GOLD = "#ffc978"
CORAL = "#ff9b86"
BLUE = "#8fb8ff"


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


_CJK = _available("PingFang SC", "Noto Sans CJK SC", "Noto Sans")
_MATH = _available("STIX Two Math", "DejaVu Sans")


def words(value, size=42, color=INK, math_font=False):
    result = Text(value, font=_MATH if math_font else _CJK, font_size=size, color=color)
    if result.width > 11.4:
        result.scale_to_fit_width(11.4)
    return result


def formula(value, size=80, color=MINT):
    return words(value, size, color, math_font=not any("\u4e00" <= ch <= "\u9fff" for ch in value))


def outline(width, height, color=LINE, fill=FIELD, opacity=1):
    return RoundedRectangle(
        width=width, height=height, corner_radius=0.22, color=color, stroke_width=2.8,
    ).set_fill(fill, opacity=opacity)


def chip(value, color=MINT):
    mark = formula(value, 63, color)
    return VGroup(outline(1.65, 1.45, color), mark)


class LessonMotion(Scene):
    def construct(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.board = self.shot["course_board"]
        self.camera.background_color = PAPER
        self.decor()
        diagram = self.shot.get("visual", {}).get("diagram", "steps")
        if diagram in {"group", "member", "nonmember"}:
            self.membership(diagram)
        elif diagram in {"reorder", "same"}:
            self.reorder(diagram == "same")
        elif diagram in {"empty", "emptyzero"}:
            self.empty(diagram == "emptyzero")
        elif diagram in {"natural", "zero", "integer", "infinite"}:
            self.numberline(diagram)
        elif diagram in {"predicate", "substitute"}:
            self.predicate(diagram == "substitute")
        elif diagram == "route":
            self.route()
        elif diagram in {"quiz", "answers"}:
            self.quiz(diagram == "answers")
        elif diagram == "symbols":
            self.symbols()
        else:
            self.steps()

    def cue(self, index, offset=0.15):
        """Start a semantic action inside its measured voice cue."""
        cues = self.shot["cue_timing"]
        if index >= len(cues):
            return
        cue = cues[index]
        target = (cue["from"] + cue["frames"] * offset) / config.frame_rate
        frames = math.floor((target - self.renderer.time) * config.frame_rate + 1e-7)
        if frames >= 1:
            self.wait(frames / config.frame_rate)

    def decor(self):
        """Quiet frame: hairline grid, chapter rail and a single accent rule under the title."""
        frame_h = config.frame_height
        frame_w = config.frame_width
        top = frame_h / 2 - 0.42
        # Faint isometric dot lattice, only in the body area so titles stay clean.
        dots = VGroup(*(Dot([x * 0.72, y * 0.72, 0], radius=0.0085, color="#1a3450")
                        for x in range(-9, 10) for y in range(-4, 3)))
        overline = words(f"{self.board['chapter']}", 21, MINT).move_to(
            LEFT * 6.36 + UP * (frame_h / 2 - 0.52), aligned_edge=LEFT)
        headline = words(self.shot["headline"], 40, INK).move_to(
            LEFT * 6.36 + UP * (frame_h / 2 - 1.04), aligned_edge=LEFT)
        accent = Line(LEFT * 6.36 + UP * (frame_h / 2 - 1.52),
                      LEFT * 6.36 + RIGHT * 0.62 + UP * (frame_h / 2 - 1.52),
                      color=MINT, stroke_width=3)
        indicators = VGroup(*(
            Line(LEFT * 0.115, RIGHT * 0.115, stroke_width=4,
                 color=MINT if i < self.board["part"] else "#2c4763")
            for i in range(self.board["total"])
        )).arrange(RIGHT, buff=0.11).move_to(RIGHT * 6.36 + UP * (frame_h / 2 - 0.55), aligned_edge=RIGHT)
        rule = Line(LEFT * 6.36 + DOWN * 3.36, RIGHT * 6.36 + DOWN * 3.36, color=RULE, stroke_width=1.2)
        self.add(dots, overline, headline, accent, indicators, rule)

    def shape(self, index):
        geometry = (Circle(radius=0.47), Triangle().scale(0.59), Square(side_length=0.89))[index]
        color = (MINT, GOLD, "#94baff")[index]
        geometry.set_stroke(color, width=4).set_fill(color, opacity=0.22)
        return VGroup(geometry, words(("圆", "三角形", "正方形")[index], 26, MUTED).next_to(geometry, DOWN, buff=0.24))

    def membership(self, kind):
        """Left: the set and its members. Right: the claim, with clear air between columns."""
        boundary = outline(7.1, 2.62, MINT, opacity=0.55).move_to(LEFT * 2.62 + UP * 0.30)
        mark = formula("M", 38).next_to(boundary, UP, buff=0.12).align_to(boundary, LEFT)
        tiles = VGroup(*(self.shape(i) for i in range(3))).arrange(RIGHT, buff=1.02).move_to(boundary)
        if kind == "group":
            is_intro = self.shot["id"] == "p02-01"
            if is_intro:
                for i, tile in enumerate(tiles):
                    tile.shift(UP * 1.02 + RIGHT * (0.58 * (i - 1)))
                self.play(*(FadeIn(tile, shift=UP * 0.14) for tile in tiles), run_time=0.65)
                self.cue(1, 0.17)
                self.play(Create(boundary), *(tile.animate.shift(DOWN * 1.02 + LEFT * (0.58 * (i - 1)))
                                               for i, tile in enumerate(tiles)), run_time=1.1)
                self.remove(*tiles)
                self.add(boundary, tiles)
                self.play(Write(mark), run_time=0.50)
            else:
                self.add(boundary, mark, tiles)
                self.cue(1)
                self.play(Indicate(tiles, color=MINT, scale_factor=1.08), run_time=0.95)
            note = words("不同对象\n→ 一个整体", 30, MINT, math_font=False)
            note.move_to(RIGHT * 4.62 + UP * 0.30)
            self.play(FadeIn(note, shift=LEFT * 0.22), run_time=0.55)
            return

        self.add(boundary, mark, tiles)
        focus = tiles[0][0]
        subject, relation, color = "圆", "∈ M", MINT
        if kind == "nonmember":
            star = Star(n=5, outer_radius=0.50, color=CORAL).set_stroke(CORAL, width=4).set_fill(CORAL, opacity=0.24)
            star.move_to(RIGHT * 4.62 + UP * 1.22)
            exterior = words("五角星", 24, CORAL).next_to(star, UP, buff=0.18)
            self.play(FadeIn(star, shift=LEFT * 1.10), Write(exterior), run_time=0.8)
            focus = star
            subject, relation, color = "五角星", "∉ M", CORAL

        query = formula("∈ M ?" if kind == "member" else "∉ M ?", 58, GOLD)
        query.move_to(RIGHT * 4.62 + DOWN * 0.36)
        self.play(FadeIn(query, shift=DOWN * 0.18), run_time=0.52)
        ring = SurroundingRectangle(focus, buff=0.15, color=GOLD if kind == "member" else CORAL,
                                    corner_radius=0.14, stroke_width=3)
        self.cue(1, 0.1)
        self.play(Create(ring), Indicate(focus, scale_factor=1.13, color=GOLD), run_time=0.75)
        resolved = VGroup(words(subject, 34, color), formula(relation, 56, color))
        resolved.arrange(RIGHT, buff=0.12).move_to(query)
        self.play(FadeOut(query), FadeIn(resolved, shift=UP * 0.17), run_time=0.57)
        if "⇔" in " ".join(self.board["items"]):
            self.cue(2)
            negation = formula("x ∉ M  ⇔  ¬(x ∈ M)", 52, GOLD).move_to(DOWN * 2.66)
            self.play(Write(negation), run_time=0.7)

    def reorder(self, equality):
        values = VGroup(*(chip(value) for value in ("2", "5", "6"))).arrange(RIGHT, buff=1.12).shift(UP * 0.74)
        if equality:
            self.add(values)
            self.cue(1)
            new = formula("{2, 5, 6} = {6, 2, 5}", 83).move_to(DOWN * 1.3)
            self.play(Write(new), run_time=0.95)
            self.cue(2)
            self.play(Indicate(new, color=GOLD, scale_factor=1.07), run_time=0.85)
            return
        self.play(*(FadeIn(value, shift=UP * 0.29) for value in values), run_time=0.55)
        self.cue(0, 0.31)
        before = [value.get_center().copy() for value in values]
        self.play(
            values[0].animate(path_arc=-0.58).move_to(before[1]),
            values[1].animate(path_arc=-0.58).move_to(before[2]),
            values[2].animate(path_arc=0.63).move_to(before[0]), run_time=1.20,
        )
        self.cue(1, 0.10)
        same = words("三个成员都还在", 39, GOLD).move_to(DOWN * 1.29)
        self.play(Write(same), run_time=0.72)

    def empty(self, compare):
        boxes = VGroup(*(outline(3.8, 2.35, MINT, opacity=0.65)
                         for _ in range(2 if compare else 1))).arrange(RIGHT, buff=1.38).shift(UP * 0.38)
        self.play(*(Create(box) for box in boxes), run_time=0.72)
        first = formula("∅" if compare else "∅  =  {}", 75).next_to(boxes[0], DOWN, buff=0.35)
        self.cue(1, 0.19)
        self.play(Write(first), run_time=0.61)
        if compare:
            token = chip("0", GOLD).move_to(boxes[1])
            right = formula("{0}", 75, GOLD).next_to(boxes[1], DOWN, buff=0.35)
            self.cue(2, 0.18)
            self.play(FadeIn(token, shift=DOWN * 1.32), Write(right), run_time=1.0)
            self.cue(3)
            self.play(Indicate(right, color=CORAL, scale_factor=1.09), run_time=0.72)

    def numberline(self, kind):
        low, high = (-4, 4) if kind == "integer" else (0, 6)
        lead = DashedLine(LEFT * 5.85, RIGHT * 5.77, color=LINE, stroke_width=3, dash_length=0.1)
        self.add(lead)
        if kind == "integer":
            self.play(GrowArrow(Arrow(LEFT * 0.03, LEFT * 5.86, color=GOLD, buff=0)),
                      GrowArrow(Arrow(RIGHT * 0.03, RIGHT * 5.86, color=MINT, buff=0)), run_time=0.73)
        else:
            self.play(GrowArrow(Arrow(LEFT * 5.87, RIGHT * 5.87, color=MINT, buff=0)), run_time=0.79)

        nodes = {}
        for index, value in enumerate(range(low, high + 1)):
            point = LEFT * 4.95 + RIGHT * (9.9 * index / (high - low))
            number = value + 1 if kind == "infinite" else value
            color = (GOLD if value <= 0 else MINT) if kind == "integer" else MUTED if kind == "natural" and value == 0 else MINT
            nodes[value] = VGroup(Dot(point, radius=0.092, color=color),
                                  formula(str(number).replace("-", "−"), 46, color).next_to(point, DOWN, buff=0.23))
        front = [node for value, node in nodes.items() if value > 0 or kind == "infinite"]
        pending = [node for value, node in nodes.items() if value <= 0 and kind != "infinite"]
        for node in front:
            self.play(FadeIn(node, shift=UP * 0.10), run_time=0.19)
        if pending:
            self.cue(1, 0.0)
            for node in reversed(pending):
                self.play(FadeIn(node, shift=UP * 0.10), run_time=0.22)
        display = {"natural":"ℕ = {1, 2, 3, …}", "zero":"ℕ₀ = {0, 1, 2, …}",
                   "integer":"ℤ = {…, −2, −1, 0, 1, 2, …}", "infinite":"n  →  n + 1"}[kind]
        value = formula(display, 66).move_to(UP * 1.43)
        self.play(Write(value), run_time=0.84)
        if kind == "infinite":
            self.cue(2)
            self.play(Indicate(nodes[high], color=GOLD, scale_factor=1.26), run_time=0.64)

    def predicate(self, substitute):
        condition = formula("x ∈ ℕ", 95).move_to(UP * 1.37)
        self.play(Write(condition), run_time=0.65)
        candidates = (
            (("3", "3 ∈ ℕ", "真", MINT), ("−1", "−1 ∈ ℕ", "假", CORAL))
            if substitute else (("x", "先选一个对象", "", GOLD),)
        )
        row = len(candidates) > 1
        for index, (number, value, verdict, color) in enumerate(candidates):
            x = 3.4 * (-1 if index == 0 else 1) if row else 0
            center = RIGHT * x + DOWN * 0.67
            self.cue(index if substitute else 1, 0.35)
            labelled = chip(number, color).move_to(center)
            self.play(FadeIn(labelled, shift=UP * 0.28), run_time=0.43)
            evaluated = formula(value, 55, color).move_to(center)
            self.play(Transform(labelled, evaluated), run_time=0.58)
            if verdict:
                self.play(Write(words(verdict, 29, color).next_to(evaluated, DOWN, buff=0.31)), run_time=0.35)

    def route(self):
        for index, value in enumerate(self.board["items"]):
            center = RIGHT * ((index-1) * 3.75)
            label = words(value, 33, MINT if index == 2 else INK).move_to(center)
            panel = outline(3.18, 1.55).move_to(center)
            self.cue(min(index, len(self.shot["cue_timing"]) - 1), 0.26)
            if index:
                self.play(GrowArrow(Arrow(center + LEFT * 2.03, center + LEFT * 1.73, color=GOLD, buff=0)), run_time=0.32)
            self.play(Create(panel), FadeIn(label, shift=UP * 0.15), run_time=0.63)

    def quiz(self, answers):
        statements = ("5 ∈ {2, 5, 6}", "0 ∈ ∅", "0 ∈ ℕ₀")
        for index, value in enumerate(statements):
            self.cue(index if not answers else 0, 0.15 + (index * 0.10 if answers else 0))
            center = UP * (1.32 - 1.25 * index)
            line = outline(9.55, 1.04, LINE).move_to(center)
            left = formula(value, 51).move_to(center + LEFT * 3.86, aligned_edge=LEFT)
            self.play(FadeIn(line), Write(left), run_time=0.5)
            if answers:
                verdict = words(("真", "假", "真")[index], 40, (MINT, CORAL, MINT)[index])
                verdict.move_to(center + RIGHT * 3.84)
                self.play(FadeIn(verdict, shift=LEFT * 0.22), run_time=0.4)

    def symbols(self):
        for index, (mark, name) in enumerate((("ℚ", "有理数"), ("ℝ", "实数"), ("ℂ", "复数"))):
            self.cue(1, 0.09 + 0.23 * index)
            x = (index - 1) * 3.2
            icon = formula(mark, 99, (GOLD, MINT, "#94baff")[index]).move_to(RIGHT * x + UP * 0.55)
            caption = words(name, 30, MUTED).next_to(icon, DOWN, buff=0.26)
            self.play(Write(icon), FadeIn(caption, shift=UP * 0.12), run_time=0.55)

    def steps(self):
        items = self.board["items"]
        if len(items) == 1:
            self.cue(1, 0.05)
            expression = formula(items[0], 94)
            self.play(Write(expression), run_time=0.95)
            if len(self.shot["cue_timing"]) > 2:
                self.cue(2, 0.24)
                self.play(Indicate(expression, color=GOLD, scale_factor=1.05), run_time=0.85)
            return
        for index, item in enumerate(items):
            cue = min(index, len(self.shot["cue_timing"]) - 1)
            self.cue(cue, 0.15 if index == cue else 0.53)
            expression = formula(item, 66 if len(items) == 2 else 57, (MINT, GOLD, "#94baff")[index])
            expression.move_to(UP * ((len(items)-1)/2-index) * 1.32)
            self.play(Write(expression), run_time=0.71)
