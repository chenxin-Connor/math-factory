"""The course's visual rules, in one place. Every scene imports from here.

The same lesson had a 21-pt chapter label on one board and a 20-pt one on the
next, a headline at 40 on one and 34 on the other, and six near-identical greys
for notes. None of it was wrong on its own; together the course looked
un-designed. So the rules live here and the scenes only name a role.

A role decides size, colour and weight. A scene never picks a font size itself:
it says what the text *is*.

    role        what it is                       size   colour
    ─────────────────────────────────────────────────────────────────────
    chapter     the section name, top left        20    mint
    headline    this shot's title, under it       34    ink
    formula     a LaTeX expression                40    mint (primary) / ink
    statement   a theorem or the result           44    ink
    note        a one-line explanation under       26    muted
               the picture
    emphasis   the one thing to look at now        26    gold
    warning    a condition that must not be       26    coral
               missed
    label      a name attached to a curve/point    26    its curve's colour
    tag        a small badge on a list item        25    muted

Spacing follows the same rule and lives in ``HEADER``: the chapter name's centre
is 0.52 below the frame top, the headline 0.52 below that, and no content is
drawn above ``content_top`` (y = 2.35), so nothing is ever crowded under the title.

One accent per shot: ``emphasis`` marks the single item the narration is on.
Two gold items on screen at once means one of them is decoration.
"""
from __future__ import annotations

import subprocess

# ── palette ───────────────────────────────────────────────────────────
PAPER = "#0b1626"     # canvas
FIELD = "#122239"     # plot area
PANEL = "#0f1e32"     # card
LINE = "#2b4664"      # axes, card border
RULE = "#1d3550"      # hairlines, progress ticks not yet reached
INK = "#f2f6fb"       # primary text
MUTED = "#9fb3c8"     # explanatory notes, carried rows
DIM = "#6b8199"       # secondary structure
MINT = "#5ee6c0"      # chapter, primary formula, progress
GOLD = "#ffc978"      # the item being emphasised
CORAL = "#ff9b86"     # a warning or a counterexample
BLUE = "#8fb8ff"      # the second curve in a comparison

# ── type roles ────────────────────────────────────────────────────────
ROLES = {
    # ── header, identical on every board ──
    "chapter":       {"size": 20, "color": MINT},
    "headline":      {"size": 34, "color": INK},
    # ── formulas: three levels, by what the formula is ──
    "statement":     {"size": 44, "color": INK},    # the theorem / the result
    "formula":       {"size": 40, "color": MINT},   # a step in the argument
    "formula_small": {"size": 32, "color": MINT},   # a supporting line, a sub-step
    "formula_tag":   {"size": 28, "color": MUTED},  # a label on a curve or axis
    # ── prose on the board ──
    "note":          {"size": 26, "color": MUTED},  # the one-line explanation
    "emphasis":      {"size": 26, "color": GOLD},   # the item the narration is on
    "warning":       {"size": 26, "color": CORAL},  # a condition that must hold
    "label":         {"size": 26, "color": MUTED},  # a name attached to an object
    "tag":           {"size": 25, "color": MUTED},  # a badge on a list item
}

# ── the header: the same on every board of every lesson ──────────────
# Distances are in Manim units from the frame edge. The frame is 14.222 x 8;
# these values put the chapter name and the headline at the same place on a
# scrolling proof board and on a fixed diagram board, so the title never jumps
# when the lesson changes chapter.
HEADER = {
    "inset": 0.75,         # left/right margin for the chapter, headline and ticks
    "chapter_y": 3.48,     # centre of the chapter label (frame top is +4)
    "headline_y": 2.96,    # centre of the headline
    "content_top": 2.35,   # nothing is drawn above this line
    "foot_y": -3.36,       # the hairline above the footer
    "tick_length": 0.115,
    "tick_gap": 0.11,
    "tick_y": 3.45,
}
MAX_TEXT_WIDTH = 11.6      # a wider line is scaled down, never clipped


def available(*candidates):
    """The first font family that is actually installed."""
    for family in candidates:
        found = subprocess.run(["fc-match", "-f", "%{family}", family],
                               capture_output=True, text=True).stdout.split(",")[0].strip()
        if found == family:
            return family
    return candidates[-1]


CJK = available("Noto Sans CJK SC", "PingFang SC", "Noto Sans")
MATH = available("STIX Two Math", "DejaVu Sans")


def style(role: str) -> dict:
    """``font_size`` and colour for a role, as Text/MathTex keyword arguments.

    Raises on a role that does not exist, so a scene cannot invent a size.
    """
    if role not in ROLES:
        raise ValueError(f"unknown text role {role!r}; choose one of {', '.join(ROLES)}")
    return {"font_size": ROLES[role]["size"], "color": ROLES[role]["color"]}


def fit(mobject, width: float = MAX_TEXT_WIDTH):
    """Scale a line down to the text column; the layout gate then sees it fit."""
    if mobject.width > width:
        mobject.scale_to_fit_width(width)
    return mobject


# ── the header, drawn once for every scene type ──────────────────────
def header(chapter: str, headline: str, part: int, total: int):
    """The pinned header as one VGroup: chapter, headline, progress ticks.

    Every scene of every lesson draws its header through this function, so the
    title is in one place at one size whether the board is a fixed diagram, a
    3D plot or a scrolling proof. The caller adds it to the scene; a scrolling
    board re-centres it on the camera with ``HEADER``'s offsets.
    """
    from manim import LEFT, RIGHT, Line, Text, VGroup, config

    left, right = -config.frame_width / 2, config.frame_width / 2
    label = Text(chapter, font=CJK, **style("chapter")).move_to(
        [left + HEADER["inset"], HEADER["chapter_y"], 0], aligned_edge=LEFT)
    title = Text(headline, font=CJK, **style("headline")).move_to(
        [left + HEADER["inset"], HEADER["headline_y"], 0], aligned_edge=LEFT)
    ticks = VGroup(*(
        Line(LEFT * HEADER["tick_length"], RIGHT * HEADER["tick_length"], stroke_width=4,
             color=MINT if index < part else RULE)
        for index in range(total)
    )).arrange(RIGHT, buff=HEADER["tick_gap"]).move_to(
        [right - HEADER["inset"], HEADER["tick_y"], 0], aligned_edge=RIGHT)
    foot = Line(
        [left + HEADER["inset"], HEADER["foot_y"], 0],
        [right - HEADER["inset"], HEADER["foot_y"], 0],
        color=RULE, stroke_width=1.2)
    return VGroup(label, title, ticks, foot)
