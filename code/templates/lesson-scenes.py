"""Full-frame Manim scenes for __ID__.

The visual language is the course default: dark ink canvas, mint accent, quiet
grid. Every shot is driven by LESSON_SHOT (written by the pipeline), so the
animation follows the narration instead of the other way round.

    python -m manim __ID__-scenes.py LessonMotion

Add a diagram handler named diagram_<visual.diagram>; a shot selects it with
"visual": {"diagram": "<name>"}. Draw real curves from real functions — a
decorative wave that does not match the mathematics is a correctness bug.
"""
import json
import math
import os
import subprocess
from pathlib import Path

from manim import (
    DOWN, LEFT, RIGHT, UP, Axes, Create, Dot, FadeIn, FadeOut, Line, MathTex, Scene,
    Text, VGroup, VMobject, Write, config,
)

PAPER = "#0b1626"
PANEL = "#0f1e32"
LINE = "#2b4664"
RULE = "#1d3550"
INK = "#f2f6fb"
MUTED = "#9fb3c8"
MINT = "#5ee6c0"
GOLD = "#ffc978"


def _available(*candidates):
    for family in candidates:
        found = subprocess.run(["fc-match", "-f", "%{family}", family],
                               capture_output=True, text=True).stdout.split(",")[0].strip()
        if found == family:
            return family
    return candidates[-1]


_CJK = _available("Noto Sans CJK SC", "PingFang SC", "Noto Sans")
_MATH = _available("STIX Two Math", "DejaVu Sans")


def words(value, size=38, color=INK, math=False):
    result = Text(value, font=_MATH if math else _CJK, font_size=size, color=color)
    if result.width > 11.6:
        result.scale_to_fit_width(11.6)
    return result


def formula(tex_source, size=48, color=MINT):
    """Typeset real LaTeX: latex -> dvi -> dvisvgm -> vector paths."""
    result = MathTex(tex_source, font_size=size, color=color)
    if result.width > 11.6:
        result.scale_to_fit_width(11.6)
    return result


class LessonMotion(Scene):
    def construct(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.board = self.shot["course_board"]
        self.camera.background_color = PAPER
        self.decor()
        diagram = self.shot.get("visual", {}).get("diagram", "steps")
        handler = getattr(self, "diagram_" + diagram.replace("-", "_"), None)
        handler() if handler else self.steps()

    # ── timing: land a beat inside the spoken cue it belongs to ────────
    def cue(self, index, offset=0.15):
        cues = self.shot.get("cue_timing", [])
        if index >= len(cues):
            return
        target = (cues[index]["from"] + cues[index]["frames"] * offset) / config.frame_rate
        frames = math.floor((target - self.renderer.time) * config.frame_rate + 1e-7)
        if frames >= 1:
            self.wait(frames / config.frame_rate)

    # ── shared frame: chapter, headline, progress ticks, baseline ─────
    def decor(self):
        fh = config.frame_height
        dots = VGroup(*(Dot([x * 0.72, y * 0.72, 0], radius=0.0085, color="#1a3450")
                        for x in range(-9, 10) for y in range(-4, 3)))
        chapter = words(self.board["chapter"], 21, MINT).move_to(
            LEFT * 6.36 + UP * (fh / 2 - 0.52), aligned_edge=LEFT)
        headline = words(self.shot["headline"], 40, INK).move_to(
            LEFT * 6.36 + UP * (fh / 2 - 1.04), aligned_edge=LEFT)
        accent = Line(LEFT * 6.36 + UP * (fh / 2 - 1.52),
                      LEFT * 6.36 + RIGHT * 0.62 + UP * (fh / 2 - 1.52), color=MINT, stroke_width=3)
        ticks = VGroup(*(
            Line(LEFT * 0.115, RIGHT * 0.115, stroke_width=4,
                 color=MINT if i < self.board["part"] else "#2c4763")
            for i in range(self.board["total"])
        )).arrange(RIGHT, buff=0.11).move_to(RIGHT * 6.36 + UP * (fh / 2 - 0.55), aligned_edge=RIGHT)
        rule = Line(LEFT * 6.36 + DOWN * 3.36, RIGHT * 6.36 + DOWN * 3.36, color=RULE, stroke_width=1.2)
        self.add(dots, chapter, headline, accent, ticks, rule)

    # ── continuity: start from the picture the previous shot ended on ─
    def slots(self, count):
        """Stable row positions. Every shot of a chapter uses the same layout, so a
        cut continues the same board instead of looking like a new page."""
        top = 1.5 if count <= 4 else 1.85
        step = 2.9 / max(count - 1, 1)
        return [UP * (top - index * step) for index in range(count)]

    def carry(self):
        """Draw what was already on the board at frame 0, in the shared layout.

        `visual.carry` holds LaTeX, `visual.carry_text` plain words. The shot then
        continues from this picture; the previous shot's last item must appear here
        in the same position and colour."""
        visual = self.shot.get("visual", {})
        tex = visual.get("carry", [])
        text = visual.get("carry_text", [])
        rows = VGroup()
        for index, item in enumerate(tex):
            rows.add(formula(item, 40, MINT).move_to(self.slots(len(tex) + len(text))[index]))
        for offset, item in enumerate(text):
            rows.add(words(item, 30, MUTED).move_to(
                self.slots(len(tex) + len(text))[len(tex) + offset]))
        self.add(rows)
        return rows

    # ── the template diagram: replace the body with this lesson's picture ─
    def diagram_template(self):
        """A statement and a picture that answers it. Keep the cue() calls so the
        picture changes while the corresponding sentence is spoken."""
        carried = self.carry()
        statement = formula(r"f \in C_c(\mathbb{R}^n)")
        label = words("把结论写出来，再问学生它为什么成立。", 30, MUTED)
        statement.move_to(UP * 0.5)
        label.next_to(statement, DOWN, buff=0.4)
        self.cue(0)
        self.play(Write(statement), run_time=1.2)
        self.cue(1, 0.5)
        self.play(FadeIn(label, shift=DOWN * 0.15))
        self.wait(0.4)

    def steps(self):
        """Fallback when a shot names no diagram: numbered steps, one per cue."""
        rows = VGroup(*[words(item, 32) for item in self.shot.get("visual", {}).get("rows", [
            self.shot["headline"], "用 visual.diagram 指定本课自己的图示"
        ])])
        rows.arrange(DOWN, aligned_edge=LEFT, buff=0.42).move_to(DOWN * 0.4)
        for index, row in enumerate(rows):
            self.cue(index)
            self.play(FadeIn(row, shift=RIGHT * 0.2), run_time=0.6)
        self.wait(0.3)
