"""The opening and closing cards every lesson has.

The opening card names the subject and the question the lesson answers before
the first word of narration; the closing card restates the title and the line
the lesson followed. Both are silent: the music carries them, and the title is
on screen, so neither has a caption.

The pipeline inserts both cards into the timeline for every lesson, with the
texts taken from the spec:

    "cards": {
      "series": "数学分析",                       (optional, the small label above the title)
      "opening": {"question": "这节课要回答的问题"},
      "closing": {"note": "这节课的主线"}
    }

The question and the closing line may be one string or a list of strings: a
list is set as that many lines, each on the alignment line. Write the breaks
yourself where a sentence ends; a line that is too long is scaled down to fit,
so break it rather than let it shrink.
"""
import json
import os
from pathlib import Path

from manim import DOWN, FadeIn, LEFT, Line, Scene, Text, UP, VGroup, config

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from tokens import CONTENT, GOLD, HEADER, PAPER, fit, progress_bar, style  # noqa: E402

LINE_GAP = 0.34   # the space between two lines of a card's question or closing line


def _text(value, role):
    """The lines of `value` (a string or a list), left-aligned and stacked."""
    if not value:
        return None
    lines = [value] if isinstance(value, str) else [line for line in value if line]
    if not lines:
        return None
    spec = style(role)
    column = VGroup(*[fit(Text(line, font_size=spec["font_size"], color=spec["color"]),
                        CONTENT["width"]) for line in lines])
    column.arrange(DOWN, aligned_edge=LEFT, buff=LINE_GAP)
    return column


class _Card(Scene):
    """A column on the header's alignment line, centred in the frame."""

    TOP = 3.4   # the layout starts here; the finished column is then centred

    def setup_card(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.camera.background_color = PAPER
        # The chapter progress runs along the bottom of every frame of the video,
        # the title cards included, so it never appears or vanishes mid-lesson.
        if self.shot.get("progress"):
            self.add(progress_bar(self.shot["progress"]))
        self.card = self.shot.get("card", {})
        self.left = -config.frame_width / 2 + HEADER["inset"]

    def rule(self):
        """A short gold line under the title, starting on the alignment line."""
        return Line([0, 0, 0], [CONTENT["width"] * 0.42, 0, 0], color=GOLD, stroke_width=3)

    def show(self, steps):
        """Lay `steps` out from the top, centre the column, then play each step.

        A step is `(mobject, animation, run_time, gap below it)`. A step whose
        mobject is None is skipped, so a card without a series label or a
        closing line keeps the same layout around its title.
        """
        present = [step for step in steps if step[0] is not None]
        top = self.TOP
        for mobject, _, _, gap in present:
            mobject.move_to([self.left + mobject.width / 2, top - mobject.height / 2, 0])
            top -= mobject.height + gap
        shift = DOWN * ((self.TOP + top) / 2 + 0.1)
        for mobject, animation, run_time, _ in present:
            mobject.shift(shift)
            self.play(animation, run_time=run_time)
            self.wait(0.25)
        total = self.shot["frames"] / config.frame_rate
        if total - self.renderer.time > 1 / config.frame_rate:
            self.wait(total - self.renderer.time)


class OpeningCard(_Card):
    def construct(self):
        self.setup_card()
        card = self.card
        kicker = _text(card.get("kicker", ""), "kicker")
        title = _text(card.get("title") or self.shot.get("headline", ""), "card_title")
        question = _text(card.get("line", ""), "card_note")
        line = self.rule()
        self.show([
            (kicker, FadeIn(kicker, shift=DOWN * 0.12), 0.5, 0.42),
            (title, FadeIn(title, shift=UP * 0.18), 1.2, 0.38),
            (line, FadeIn(line), 0.6, 0.62),
            (question, FadeIn(question, shift=UP * 0.12), 0.8, 0),
        ])


class ClosingCard(_Card):
    def construct(self):
        self.setup_card()
        card = self.card
        title = _text(card.get("title") or self.shot.get("headline", ""), "card_title")
        note = _text(card.get("line", ""), "card_note")
        line = self.rule()
        self.show([
            (title, FadeIn(title, shift=UP * 0.18), 1.0, 0.38),
            (line, FadeIn(line), 0.5, 0.62),
            (note, FadeIn(note, shift=UP * 0.12), 0.8, 0),
        ])
