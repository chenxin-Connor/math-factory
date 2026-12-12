"""A board the camera walks down: continuity for content that outgrows one screen.

A proof does not fit on one screen, and cutting to a fresh screen for every step
loses the thread. This scene keeps the whole argument on one tall board: rows are
written one by one, the camera slides down as the argument grows, and the next shot
starts with the rows the previous one already wrote (``carry_rows``), at the scroll
position it ended on (``scroll_start``). The chapter label and progress ticks stay
pinned to the frame, so the viewer always knows where in the lesson they are.

Shot contract (the pipeline passes the shot as LESSON_SHOT):

    "manim_scene": "ScrollBoard",
    "manim_full_frame": true,
    "visual": {
        "carry_rows": ["ε > 0", "A 紧"],         # already written when this shot starts
        "rows": ["f − δ_k ∗ f 写成积分", "…"],   # written during this shot, in speech order
        "scroll_start": 2                       # row index the camera is looking at
    }

Row strings are LaTeX by default; prefix plain Chinese with "text:".
The lesson's scene file only needs:

    import sys; from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code" / "manim"))
    from scroll_board import ScrollBoard
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

from manim import (
    Create, Dot, DOWN, LEFT, RIGHT, UP, Line, MathTex, MovingCameraScene, SurroundingRectangle,
    Rectangle, Text, VGroup, Write, config,
)

PAPER = "#0b1626"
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


# Seconds spent on one row: the board moves up to make room, the row is written,
# then it settles before the next move.
SCROLL, WRITE, HOLD = 0.8, 0.9, 0.8
FIRST_LINE = 1.0     # the first new row starts this far into the narration
MARGIN = 0.3         # slack kept before the shot's narration ends


def row_plan(speech: float, fresh: int):
    """When each new row starts to be written, and the pace of the moves.

    Returns ``[(start_seconds, pace)]``, one entry per new row. ``pace`` scales
    the write, the hold and the scroll (1.0 is the normal, unhurried speed).

    Rows are spread over the narration, each in the middle of an equal share of
    it where the time allows. The spread is capped so that the last row, with
    its write, its hold and the scroll that makes room for the next line, is
    finished before the shot ends: a row still being written at the cut would
    jump to its finished state on the next shot, and its scroll would be lost.
    """
    if fresh <= 0:
        return []
    cycle = SCROLL + WRITE + HOLD
    pace = min(1.0, max(0.25, (speech - FIRST_LINE - MARGIN) / (fresh * cycle)))
    latest = max(FIRST_LINE, speech - MARGIN - cycle)
    stride = max(cycle * pace,
                 min(speech / fresh, (latest - FIRST_LINE) / max(fresh - 1, 1)))
    return [(FIRST_LINE + stride * offset, pace) for offset in range(fresh)]


def _row(source: str, size: int = 34):
    """One board row, kept inside the frame: a long line is scaled, never clipped."""
    if source.startswith("text:"):
        row = Text(source[5:], font=_CJK, font_size=size - 4, color=MUTED)
    else:
        row = MathTex(source, font_size=size, color=INK)
    if row.width > 10.8:
        row.scale_to_fit_width(10.8)
    return row


class ScrollBoard(MovingCameraScene):
    """One continuous board for a long argument."""

    GAP = 1.05          # vertical distance between rows
    TOP = 3.2           # y of the first row
    LEAD = 1.35        # newest row sits this far below the frame centre

    def construct(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.board = self.shot["course_board"]
        visual = self.shot.get("visual", {})
        carried = list(visual.get("carry_rows", []))
        fresh = list(visual.get("rows", []))
        self.rows = [_row(source) for source in carried + fresh]
        self.new_from = len(carried)
        self.camera.background_color = PAPER
        for index, row in enumerate(self.rows):
            row.move_to(UP * self.row_y(index))
        # The board surface goes on first: anything added later (rows, header) draws
        # above it. Adding it after the carried rows hid them behind an opaque panel,
        # which is why only the line being written stayed visible.
        self.camera.frame.set_y(self.row_y(visual.get("scroll_start", self.new_from)) + self.LEAD)
        self.add(self._backdrop())
        self.add(*self.rows[: self.new_from])  # the board already looks like the last shot
        for row in self.rows:
            # Rows that scroll past the top edge fade instead of being cut in half:
            # the board reads as continuing above the frame, like a page being written.
            row.add_updater(lambda mobject, row=row: self._fade_above(row))

        # The camera is already set, so the header is placed against the frame the
        # viewer sees, and stays in the same place from the first frame onwards.
        chrome = self._chrome()
        self._place_chrome(chrome)
        self.add(chrome)

        if self.new_from < len(self.rows):
            # One row at a time, in step with the narration: the board moves up to make
            # room, the row is written at the writing line, and it settles before the
            # next one. Every move finishes inside this shot (see ``row_plan``).
            speech = sum(cue["frames"] for cue in self.shot.get("cue_timing", [])) / config.frame_rate
            fresh = len(self.rows) - self.new_from
            plan = row_plan(speech, fresh)
            for index, (start, pace) in zip(range(self.new_from, len(self.rows)), plan):
                # The board moves up to make room just before the row is written.
                self.wait_until(start - SCROLL * pace)
                self.scroll_to(index, SCROLL * pace)
                self.wait_until(start)
                self.play(Write(self.rows[index]), run_time=WRITE * pace)
                self.wait(HOLD * pace)
            if plan:
                # Make room for the next shot's first row at the end of the narration,
                # so the cut lands on the view the next shot opens with and the board
                # never jumps at the cut.
                pace = plan[-1][1]
                self.wait_until(speech - MARGIN - SCROLL * pace)
                self.scroll_to(len(self.rows), SCROLL * pace)
        elif self.rows:
            # A shot that only carries the argument forward still moves: it closes the
            # current step instead of showing a frozen frame. Highlight a row that is
            # actually on screen, so the motion is visible.
            frame_top, frame_bottom = self.camera.frame.get_top()[1], self.camera.frame.get_bottom()[1]
            visible = [row for row in self.rows
                       if frame_bottom < row.get_center()[1] < frame_top]
            box = SurroundingRectangle(visible[-1] if visible else self.rows[-1],
                                       color=GOLD, buff=0.18, stroke_width=2.4)
            self.play(self.camera.frame.animate.shift(DOWN * 0.22), run_time=0.8)
            self.play(Create(box), run_time=0.5)
            self.wait(0.4)

    # ── layout ────────────────────────────────────────────────────────
    def row_y(self, index: int) -> float:
        return self.TOP - index * self.GAP

    def cue(self, index: int, offset: float = 0.15):
        """Land the next row inside the spoken cue it belongs to."""
        cues = self.shot.get("cue_timing", [])
        if index >= len(cues):
            return
        target = (cues[index]["from"] + cues[index]["frames"] * offset) / config.frame_rate
        frames = math.floor((target - self.renderer.time) * config.frame_rate + 1e-7)
        if frames >= 1:
            self.wait(frames / config.frame_rate)

    def scroll_to(self, index: int, run_time: float):
        """Slide the camera so row ``index`` sits in the lower third of the frame."""
        target = self.row_y(index) + self.LEAD
        current = self.camera.frame.get_y()
        if abs(current - target) < 1e-6:
            return
        # A constant, unhurried move keeps the pace even when the argument speeds up.
        self.play(self.camera.frame.animate.set_y(target), run_time=run_time)

    def wait_until(self, seconds: float):
        """Hold until a moment of the narration, so a row lands on its own sentence."""
        frames = math.floor((seconds - self.renderer.time) * config.frame_rate + 1e-7)
        if frames >= 1:
            self.wait(frames / config.frame_rate)

    def _fade_above(self, row):
        limit = self.camera.frame.get_top()[1] - 0.55
        row.set_opacity(0.16 if row.get_center()[1] > limit else 1.0)

    # ── pinned header: identical on every board, so the title never moves ──
    def _chrome(self):
        """Chapter, headline and progress ticks, pinned to the frame.

        The header sits in the same place on every shot, so the eye never has to
        find the title again when the cut changes.
        """
        chapter = Text(self.board["chapter"], font=_CJK, font_size=20, color=MINT)
        headline = Text(self.shot["headline"], font=_CJK, font_size=34, color=INK)
        ticks = VGroup(*(
            Line(LEFT * 0.115, RIGHT * 0.115, stroke_width=4,
                 color=MINT if i < self.board["part"] else "#2c4763")
            for i in range(self.board["total"])
        )).arrange(RIGHT, buff=0.11)
        chrome = VGroup(chapter, headline, ticks)
        chrome.add_updater(lambda group: self._place_chrome(group))
        return chrome

    def _place_chrome(self, group):
        frame = self.camera.frame
        top, left, right = frame.get_top()[1], frame.get_left()[0], frame.get_right()[0]
        chapter, headline, ticks = group
        chapter.move_to([left + 0.55, top - 0.40, 0], aligned_edge=LEFT)
        headline.move_to([left + 0.55, top - 0.92, 0], aligned_edge=LEFT)
        ticks.move_to([right - 0.55, top - 0.40, 0], aligned_edge=RIGHT)

    # ── quiet grid: the board is never an empty black frame ────────────
    def _backdrop(self):
        """Canvas and dot grid, pinned to the camera so the opening frame is never
        a blank colour: the viewer sees the board's surface before the first line."""
        surface = Rectangle(width=config.frame_width + 2, height=config.frame_height + 2,
                            fill_color=PAPER, fill_opacity=1, stroke_width=0)
        dots = VGroup(*(
            Dot([x * 0.72, y * 0.72, 0], radius=0.0085, color="#1a3450")
            for x in range(-10, 11) for y in range(-6, 7)
        ))
        backdrop = VGroup(surface, dots)
        backdrop.add_updater(lambda group: group.move_to(self.camera.frame.get_center()))
        return backdrop
