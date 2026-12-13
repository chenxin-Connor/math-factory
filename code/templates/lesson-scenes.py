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
import sys
from pathlib import Path

# The course's visual rules: colours, text roles and the header live in
# code/manim/tokens.py, one definition shared by every lesson. A scene names a
# role (chapter / headline / formula / note / emphasis / warning / label); it
# never picks a font size itself.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code" / "manim"))
from tokens import (  # noqa: E402
    CJK, CORAL, FIELD, GOLD, INK, LINE, MINT, MUTED, PANEL, PAPER, RULE, fit, header, style,
)

from manim import (  # noqa: E402
    DOWN, LEFT, RIGHT, UP, Axes, Create, Dot, FadeIn, FadeOut, Line, MathTex, Scene,
    Text, VGroup, VMobject, Write, config,
)


def words(value, size=None, color=None, role="note", math=False):
    """Chinese prose on the board; size and colour follow from the role."""
    spec = style(role)
    result = Text(value, font=CJK, font_size=size or spec["font_size"], color=color or spec["color"])
    return fit(result)


def formula(tex_source, size=None, color=None, role="formula"):
    """Typeset real LaTeX: latex -> dvi -> dvisvgm -> vector paths."""
    spec = style(role)
    result = MathTex(tex_source, font_size=size or spec["font_size"], color=color or spec["color"])
    return fit(result)


class LessonMotion(Scene):
    opening = False     # nothing has been drawn in this shot yet
    OPENING_FRAMES = 6  # the first move of a shot starts within 0.2 s

    def construct(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.board = self.shot["course_board"]
        self.camera.background_color = PAPER
        self.decor()
        self.opening = True
        diagram = self.shot.get("visual", {}).get("diagram", "steps")
        handler = getattr(self, "diagram_" + diagram.replace("-", "_"), None)
        handler() if handler else self.steps()

    # ── timing: land a beat inside the spoken cue it belongs to ────────

    def play(self, *animations, **kwargs):
        self.opening = False
        return super().play(*animations, **kwargs)
    def cue(self, index, offset=0.15):
        cues = self.shot.get("cue_timing", [])
        if index >= len(cues):
            return
        target = (cues[index]["from"] + cues[index]["frames"] * offset) / config.frame_rate
        frames = math.floor((target - self.renderer.time) * config.frame_rate + 1e-7)
        if self.opening and index == 0 and frames > self.OPENING_FRAMES:
            # The first move of a shot starts at once. Waiting for a point inside
            # the first sentence left the board empty for seconds while the
            # narration had already begun.
            frames = self.OPENING_FRAMES
        if frames >= 1:
            self.wait(frames / config.frame_rate)

    # ── shared frame: chapter, headline, progress ticks, baseline ─────
    def decor(self):
        # No accent bar under the headline: the review asked for it to go.
        self.add(dots, header(self.board["chapter"], self.shot["headline"],
                              self.board["part"], self.board["total"], self.shot.get("progress")))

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

    # The history board every lesson opens with (code/manim/history.py): the
    # lesson supplies visual.timeline, the shared board draws it.
    def diagram_history(self):
        from history import history_board

        history_board(self)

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
