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
        "figure": "dirac-properties",           # optional pinned picture (right column)
        "rows": [                                # written during this shot, in speech order
            "= \\left| \\int_{\\mathbb{R}^n} \\delta_k(y)\\, f(x-y)\\, dy \\right|",
            {"tex": "\\leq \\int \\delta_k(y) |f(x)-f(x-y)| dy",
             "focus": [{"at": 0.35, "part": "\\delta_k(y)", "why": "被积函数的权重"},
                       {"at": 0.70, "part": "|f(x)-f(x-y)|", "why": "一致连续控制的就是这一项"}]}
        ],
        "scroll_start": 2                       # row index the camera is looking at
    }

A row with ``focus`` points at the part the narration is on. Each entry names a
substring of the row's own LaTeX (``part``) and the moment in the shot's
narration (``at``, a fraction from 0 to 1). At that moment the part alone turns
gold, so the viewer sees which symbol is being spoken about; the rest of the
line keeps its colour and brightness. The next entry moves the highlight, and
the end of the last one restores the line. The substring must be part of the row's LaTeX — a focus that
matches nothing is a mistake in the lesson, and the layout gate reports it.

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
from pathlib import Path

from manim import (
    Create, DOWN, LEFT, RIGHT, UP, Line, MathTex, MovingCameraScene, SurroundingRectangle, Transform,
    Rectangle, Text, VGroup, Write, config,
)

try:  # the pipeline adds code/manim to sys.path; a direct manim run may not
    from tokens import (  # noqa: F401
        CJK as _CJK, GOLD, HEADER, INK, LINE, MINT, MUTED, PAPER, RULE, CONTENT, fit, header, math as _math, style,
    )
except ImportError:  # pragma: no cover
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent))
    from tokens import (  # noqa: F401
        CJK as _CJK, GOLD, HEADER, INK, LINE, MINT, MUTED, PAPER, RULE, CONTENT, fit, header, math as _math, style,
    )


# Seconds spent on one row: the board moves up to make room, the row is written,
# then it settles before the next move.
SCROLL, WRITE, HOLD = 0.8, 0.9, 0.8
FIRST_LINE = 1.0     # the first new row starts this far into the narration
MARGIN = 0.3         # slack kept before the shot's narration ends
EMPTY_FIRST = 0.25   # on a page that opens empty, the first row starts at once


def row_plan(speech: float, fresh: int, empty: bool = False):
    """When each new row starts to be written, and the pace of the moves.

    Returns ``[(start_seconds, pace)]``, one entry per new row. ``pace`` scales
    the write, the hold and the scroll (1.0 is the normal, unhurried speed).

    ``empty`` is a page that opens with neither a carried line nor a picture.
    Its first row is written as the page appears, so the viewer never lands on
    a blank board while the narration has already started.

    Rows are spread over the narration, each in the middle of an equal share of
    it where the time allows. The spread is capped so that the last row, with
    its write, its hold and the scroll that makes room for the next line, is
    finished before the shot ends: a row still being written at the cut would
    jump to its finished state on the next shot, and its scroll would be lost.
    """
    if fresh <= 0:
        return []
    cycle = SCROLL + WRITE + HOLD
    first = EMPTY_FIRST if empty else FIRST_LINE
    pace = min(1.0, max(0.25, (speech - first - MARGIN) / (fresh * cycle)))
    latest = max(first, speech - MARGIN - cycle)
    stride = max(cycle * pace,
                 min(speech / fresh, (latest - first) / max(fresh - 1, 1)))
    return [(first + stride * offset, pace) for offset in range(fresh)]


TEXT_WIDTH = CONTENT["width"]
# The pinned picture's column on the right, and the text column beside it.
FIGURE = {"x": 4.3, "width": 5.0, "top": 1.95, "bottom": -3.0, "text": 6.7}   # text: scaled with ROLES




def _row(source, width: float = TEXT_WIDTH):
    """One board row, kept inside the frame: a long line is scaled, never clipped.

    ``source`` is either a LaTeX string or ``{"tex": ..., "focus": [{"part": ...}]}``.
    The row is cut at every identity term and every focus part, so Manim keeps
    each as its own submobject: the identity terms are coloured by object and a
    focus part can be lit while the narration is on it. Returns the mobject and
    the focus list (empty for a plain string).

    ``width`` is the text column: narrower when the shot pins a figure beside it.
    """
    focus = []
    if isinstance(source, dict):
        focus = list(source.get("focus") or [])
        source = source["tex"]
    if source.startswith("text:"):
        row = Text(source[5:], font=_CJK, **style("note"))
        row = fit(row, width)
        row.focus_pieces, row.piece_colors = [], []
    else:
        row = _math(source, "formula", parts=[entry.get("part", "") for entry in focus])
        row = fit(row, width)
    return row, focus


class ScrollBoard(MovingCameraScene):
    """One continuous board for a long argument."""

    PAD = 0.26          # clear space between one row's edge and the next (rows are formula-sized)
    # The first row starts below the pinned header: tokens.HEADER reserves the
    # top of the frame for the chapter, the headline and the progress ticks.
    TOP = HEADER["content_top"] - 0.45
    CLEAR = 1.15        # the newest row keeps this much space above the footer

    def construct(self):
        self.shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.board = self.shot["course_board"]
        visual = self.shot.get("visual", {})
        carried = list(visual.get("carry_rows", []))
        fresh = list(visual.get("rows", []))
        figure_name = visual.get("figure")
        # The text column keeps to the left so a pinned picture has its own space
        # on the right; rows never run under it.
        text_width = FIGURE["text"] if figure_name else TEXT_WIDTH
        built = [_row(source, text_width) for source in carried + fresh]
        self.rows = [mobject for mobject, _ in built]
        self.focus = [entries for _, entries in built]
        self.new_from = len(carried)
        self.camera.background_color = PAPER
        left = -config.frame_width / 2 + HEADER["inset"] if figure_name else 0
        left = left if figure_name else -TEXT_WIDTH / 2
        # Rows are stacked by their own height: an integral is twice as tall as
        # a plain line, and a fixed pitch made one row sit on the row above it.
        self.centres = []
        edge = self.TOP
        for row in self.rows:
            edge -= row.height / 2
            self.centres.append(edge)
            edge -= row.height / 2 + self.PAD
        self.centres.append(edge - 0.3)      # where the next shot's first row lands
        for row, centre in zip(self.rows, self.centres):
            # Every row hangs from the same left edge as the header, whether
            # or not a picture shares the board.
            row.move_to([left, centre, 0], aligned_edge=LEFT)
        # The board surface goes on first: anything added later (rows, header) draws
        # above it. Adding it after the carried rows hid them behind an opaque panel,
        # which is why only the line being written stayed visible.
        self.camera.frame.set_y(self.camera_y(visual.get("scroll_start", self.new_from)))
        self.add(self._backdrop())
        self.figure = None
        if figure_name:
            self.figure = self._figure(figure_name)
            self.add(self.figure)
        self.add(*self.rows[: self.new_from])  # the board already looks like the last shot
        for row in self.rows:
            # Rows that scroll past the top edge fade instead of being cut in half:
            # the board reads as continuing above the frame, like a page being written.
            # The fade only tracks the camera; a row's focus state is its own, so
            # the updater never repaints a row whose opacity a focus animation owns.
            row.add_updater(lambda mobject, row=row: self._fade_above(row))
        self._apply_fades()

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
            plan = row_plan(speech, fresh, empty=not self.rows[:self.new_from] and self.figure is None)
            for index, (start, pace) in zip(range(self.new_from, len(self.rows)), plan):
                # The board moves up to make room just before the row is written.
                self.wait_until(start - SCROLL * pace)
                self.scroll_to(index, SCROLL * pace)
                self.wait_until(start)
                self.play(Write(self.rows[index]), run_time=WRITE * pace)
                self.wait(HOLD * pace)
                # A shot with a pinned figure may change it as each row lands, so
                # the picture tells the same step the narration just wrote.
                if self.figure is not None:
                    # The beat is the row's place on the whole board (carried rows
                    # included), so a figure's state continues across shots instead
                    # of restarting the same change on every cut.
                    self.figure_beat(index + 1)
                self._play_focus(index, start + WRITE * pace + HOLD * pace,
                                 self._next_start(index, plan, speech))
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

    # ── the pinned figure: a picture that shares the board with the proof ──
    def figure_beat(self, beat):
        """Change the pinned figure for row ``beat`` (1 = the first fresh row).

        The base scene does nothing; a lesson overrides it to animate the
        picture in step with the argument, e.g. to squeeze the bump when the
        narration reaches the third property.
        """
        return None

    def build_figure(self, name):
        """Draw the picture named by ``visual.figure``.

        A lesson overrides this to return a VGroup placed inside ``FIGURE``.
        Returning nothing leaves the right column empty, which the layout gate
        would report as a shot with no content, so a lesson that names a figure
        must draw one.
        """
        return None

    def _figure(self, name):
        group = self.build_figure(name)
        if group is None:
            raise ValueError(f"visual.figure {name!r} drew nothing; "
                             "implement build_figure in the lesson scene")
        box = FIGURE
        group.move_to([box["x"], (box["top"] + box["bottom"]) / 2, 0])
        # Fit the figure to its column on both axes: a figure is often taller than
        # it is wide (a narrow tall spike), and scaling only the width let it run
        # past the right edge of the frame.
        if group.width > box["width"] or group.height > box["top"] - box["bottom"]:
            group.scale_to_fit_width(box["width"])
            if group.height > box["top"] - box["bottom"]:
                group.scale_to_fit_height(box["top"] - box["bottom"])
        # The figure is pinned to the camera like the header: it is the same
        # picture while the argument scrolls past it on the left.
        group.pin = lambda: group.move_to(
            [box["x"], self.camera.frame.get_y() + (box["top"] + box["bottom"]) / 2, 0])
        # Pin once here, before anything is drawn. Manim skips updater functions
        # while it holds a still frame, and a shot opens on just such a hold, so
        # a position that only the updater ever set left the picture at the
        # bottom edge of the first second of every shot that has one.
        group.pin()
        group.add_updater(lambda mob: mob.pin())
        group.set_z_index(2)
        return group

    # ── pointing: light up the part the narration is on ────────────────
    def _next_start(self, index, plan, speech):
        """When the next row starts, or the end of the shot for the last row."""
        position = index - self.new_from
        if position + 1 < len(plan):
            return plan[position + 1][0] - SCROLL * plan[position + 1][1]
        return speech - MARGIN - SCROLL * plan[-1][1]

    def _play_focus(self, index, begin, end):
        """Light each focus part gold in turn; nothing else on the line changes.

        ``at`` is a fraction of the row's own speaking window, so the highlight
        lands on the words that name the part. The window runs from the end of
        the row's write to the start of the next row's move: exactly the stretch
        of narration in which this row is the newest line.

        Only the part being spoken about is recoloured gold. The rest of the
        line keeps its own colour and its full brightness: a highlight adds
        light, it does not take it away from everything beside it. Moving to
        the next part returns the previous one to its own colour (the object's
        identity colour, not a flat formula colour), and the end of the window
        returns the last part as well.
        """
        entries = sorted((self.focus[index] if index < len(self.focus) else []),
                         key=lambda item: item.get("at", 0))
        if not entries or end <= begin:
            return
        row = self.rows[index]
        span = end - begin
        texts = getattr(row, "focus_pieces", [])
        colours = getattr(row, "piece_colors", [])

        def locate(wanted):
            """The run of pieces that spells ``wanted``.

            A focus part may itself contain an identity term (``\\delta_k(y)`` is
            cut again at ``\\delta_k``), so the highlight is a run of pieces.
            """
            wanted = wanted.strip()
            for start in range(len(texts)):
                if not "".join(texts[start:]).startswith(wanted):
                    continue
                for stop in range(start + 1, len(texts) + 1):
                    joined = "".join(texts[start:stop])
                    if joined == wanted or (joined.startswith(wanted)
                                            and not joined[len(wanted):].strip("\\,;!:")):
                        return start, stop
            # A focus that names nothing in the row is a lesson error: fail the
            # render with the row's own text rather than showing a silent skip.
            raise ValueError(f"focus part not found in row: {wanted!r} "
                             f"({row.tex_string[:60]!r})")

        def own(pieces):
            """Animations returning pieces to the colour each piece is printed in."""
            return [piece.animate.set_color(colours[row.submobjects.index(piece)])
                    for piece in pieces]

        def gold(pieces):
            return [piece.animate.set_color(GOLD) for piece in pieces]

        previous = []
        for order, entry in enumerate(entries):
            start, stop = locate(entry.get("part", ""))
            current = row.submobjects[start:stop]
            self.wait_until(begin + span * float(entry.get("at", 0)))
            if previous:
                self.play(*own(previous), run_time=0.25)
            self.play(*gold(current), run_time=0.35)
            previous = current
            if order == len(entries) - 1:
                self.wait_until(end)
                # Every piece returns to its own colour: the object's identity
                # colour, which may itself be gold (epsilon).
                self.play(*own(row.submobjects), run_time=0.25)
            else:
                self.wait(0.3)

    def _focus_rows(self):
        return [index for index in range(self.new_from, len(self.rows)) if self.focus[index]]

    # ── layout ────────────────────────────────────────────────────────
    def row_y(self, index: int) -> float:
        return self.centres[index]

    def camera_y(self, index: int) -> float:
        """The camera height for writing row ``index``.

        The board is a page written from the top down. While the rows fit on the
        page the camera stays at its home position, with the first row just under
        the header; it does not start with the first line down in the lower third
        and the top of the page empty. It moves up only when the row being written
        would fall below the page, and then by just enough to bring that row
        back in above the footer.
        """
        bottom = (self.rows[index].get_bottom()[1] if index < len(self.rows)
                  else self.centres[index] - 0.3)
        # ``TOP`` places the first row a little under the header line while the
        # camera is at its default position. That position is the page's home.
        home = 0.0
        return min(home, bottom + config.frame_height / 2 - self.CLEAR)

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
        """Move the camera up as far as row ``index`` needs, and no further."""
        target = self.camera_y(index)
        current = self.camera.frame.get_y()
        if abs(current - target) < 1e-6:
            return
        # A constant, unhurried move keeps the pace even when the argument speeds up.
        # The rows fade out as the camera moves, so nothing slides out from under
        # the title and stays visible until the move ends.
        limit = target + HEADER["content_top"]
        moves = [self.camera.frame.animate.set_y(target)]
        for row in self.rows:
            goal = 0.0 if row.get_top()[1] > limit else 1.0
            visible = max(getattr(row, "fill_opacity", 1) or 0,
                          getattr(row, "stroke_opacity", 1) or 0)
            if abs(visible - goal) < 0.02:
                continue
            moves.append(row.animate.set_opacity(goal))
        self.play(*moves, run_time=run_time)
        self._apply_fades()

    def morph(self, figure, targets, run_time=0.9):
        """Transform parts of the pinned figure and keep the results pinned.

        A Transform hands the scene its target object. The old object was a
        member of the pinned figure and moved with it on every scroll; the
        target is not, so it stayed in place while the axes scrolled away and
        the curve floated above them. Swapping the target into the figure keeps
        the picture and its axes together.
        """
        olds = [getattr(figure, name) for name in targets]
        self.play(*[Transform(old, targets[name]) for old, name in zip(olds, targets)],
                  run_time=run_time)
        for name, old in zip(targets, olds):
            slot = figure.submobjects.index(old)
            figure.submobjects[slot] = targets[name]
            setattr(figure, name, targets[name])

    def _apply_fades(self):
        """Paint the rows that have scrolled past the header.

        Called after every camera move and once at the start, so the picture a
        cut lands on is already correct. A focus never changes a row's opacity,
        so every row is painted to its faded or full value here.
        """
        # A row is hidden once its centre passes the header line: at 16% it was
        # still visible above the title, which read as a stray line of formula.
        # The opaque strip behind the header covers the band above it, and a
        # fully transparent row cannot show through anything.
        # tokens.HEADER["content_top"] is the line nothing may cross; a row whose
        # centre passes it is hidden, so it never shows through the title.
        limit = self.camera.frame.get_y() + HEADER["content_top"]
        for row in self.rows:
            # By the row's top edge: a row vanishes as soon as it reaches the
            # title's line, so no part of it is ever left under the headline.
            target = 0.0 if row.get_top()[1] > limit else 1.0
            row.scrolled_opacity = target
            row.set_opacity(target)

    def wait_until(self, seconds: float):
        """Hold until a moment of the narration, so a row lands on its own sentence."""
        frames = math.floor((seconds - self.renderer.time) * config.frame_rate + 1e-7)
        if frames >= 1:
            self.wait(frames / config.frame_rate)

    def _fade_above(self, row):
        """Record whether a row has scrolled past the header.

        Only the state lives here. Applying opacity from an updater would repaint
        the row on every frame, and with it the gold part a focus animation had
        just lit. ``_apply_fades`` paints the rows after each camera move.
        """
        limit = self.camera.frame.get_y() + HEADER["content_top"]
        row.scrolled_opacity = 0.0 if row.get_top()[1] > limit else 1.0

    # ── pinned header: identical on every board, so the title never moves ──
    def _chrome(self):
        """Chapter, headline and progress bar, drawn by ``tokens.header``.

        The same function draws the header of every scene in the course, so the
        title is one size at one place whether the board scrolls or not.
        """
        chrome = header(self.board["chapter"], self.shot["headline"],
                        self.board["part"], self.board["total"], self.shot.get("progress"))
        # An opaque strip behind the header: rows scrolling past the title would
        # otherwise show through it (the rows fade, but the paper is translucent
        # to them). The strip is the board's own colour, so it is invisible.
        strip = Rectangle(
            width=config.frame_width + 2,
            height=config.frame_height / 2 - HEADER["content_top"] + 0.12,
            fill_color=PAPER, fill_opacity=1, stroke_width=0,
        )
        strip.move_to([0, config.frame_height / 2 - strip.height / 2 + 0.06, 0])
        strip.pin = lambda: strip.move_to(
            [0, self.camera.frame.get_top()[1] - strip.height / 2 + 0.06, 0])
        strip.pin()
        strip.add_updater(lambda mobject: mobject.pin())
        self.add(strip)
        # tokens.header lays the group out for a camera centred on y=0. The
        # updater then moves it to the camera's centre on every frame — with an
        # absolute move, because a relative shift would accumulate each frame
        # and the title would drift down the screen as the board scrolled.
        chrome.base_center = chrome.get_center().copy()
        chrome.add_updater(lambda group: self._place_chrome(group))
        self._place_chrome(chrome)
        return chrome

    def _place_chrome(self, group):
        """Pin the header to the camera frame, which is the frame the viewer sees."""
        frame = self.camera.frame
        group.move_to(group.base_center + UP * frame.get_y())

    # ── the board surface ───────────────────────────────────────────────
    def _backdrop(self):
        """The canvas, pinned to the camera. It is flat: the board's own rows
        are what fill the frame, and a grid of dots behind them is noise."""
        surface = Rectangle(width=config.frame_width + 2, height=config.frame_height + 2,
                            fill_color=PAPER, fill_opacity=1, stroke_width=0)
        surface.is_chrome = True
        surface.pin = lambda: surface.move_to(self.camera.frame.get_center())
        surface.pin()
        surface.add_updater(lambda group: group.pin())
        return surface
