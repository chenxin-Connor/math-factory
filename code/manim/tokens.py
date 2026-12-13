"""The course's visual rules, in one place. Every scene imports from here.

A role decides size, colour and weight. A scene never picks a font size itself:
it says what the text *is*.

    role        what it is                       size   colour
    ─────────────────────────────────────────────────────────────────────
    chapter     the section name, top left        26    mint
    headline    this shot's title, under it       42    ink
    formula     a LaTeX expression                52    ink, each object in its own colour
    statement   a theorem or the result           60    ink
    formula_small a supporting line, a sub-step   44    ink
    formula_tag a label on a curve or axis        36    muted
    note        a one-line explanation            34    muted
    emphasis   the one thing to look at now       34    gold
    warning    a condition that must not be       34    coral
               missed
    label      a name attached to a curve/point   36    its curve's colour
    tag        a small badge on a list item        34    muted

Two ideas carry the look, both taken from 3Blue1Brown:

* **Hue is identity.** A mathematical object keeps one colour for the whole
  lesson, in every formula and every picture: ``f`` is blue, ``g`` and the
  mollifier are mint, ``\\delta_k`` is coral, ``\\varepsilon`` is gold and the
  compact set ``A`` is green. ``IDENTITY`` below is the table; ``math`` colours
  each occurrence without the lesson having to mark it up by hand, so a term
  in a formula and the curve it names are always the same colour.
* **Light is hierarchy.** The body of a formula is white; what is being spoken
  about turns gold. Nothing beside it is dimmed: a highlight adds light.

One accent per shot: ``emphasis`` marks the single item the narration is on.
Two gold items on screen at once means one of them is decoration.
"""
from __future__ import annotations

import re
import subprocess

# ── palette ───────────────────────────────────────────────────────────
PAPER = "#303338"     # canvas: a flat, neutral dark grey
PANEL = "#3a3e45"     # card
FIELD = PANEL         # kept for older scenes
LINE = "#8d94a0"      # axes, card border
RULE = "#50565f"      # hairlines, progress ticks not yet reached
INK = "#ffffff"       # primary text and the body of every formula
MUTED = "#c3c9d1"     # explanatory notes
DIM = "#939aa5"       # secondary structure
MINT = "#5ee6c0"      # g, the mollifier eta, the chapter label
GOLD = "#ffcf5c"      # the item being emphasised; epsilon
CORAL = "#ff8570"     # delta_k; a warning or a counterexample
BLUE = "#6fa8ff"      # f, the function being approximated
GREEN = "#7ee787"     # the compact set A
MINT_DEEP = "#2a8f77"  # the shaded half of a 3D surface checkerboard

# ── hue is identity ──────────────────────────────────────────────────
# (regular expression, colour), tried in order at every top-level position of a
# formula. A match that sits inside braces or \left…\right is skipped, so the
# split never breaks a LaTeX group. Longest first where one is a prefix of another.
IDENTITY = (
    (r"\\delta_k", CORAL),
    (r"\\eta", MINT),
    (r"\\varepsilon", GOLD),
    (r"\\delta", GOLD),
    (r"(?<![A-Za-z\\])f(?![A-Za-z])", BLUE),
    (r"(?<![A-Za-z\\])g(?![A-Za-z])", MINT),
    (r"(?<![A-Za-z\\])A(?![A-Za-z])", GREEN),
)
_IDENTITY = [(re.compile(pattern), colour) for pattern, colour in IDENTITY]

# ── type roles ────────────────────────────────────────────────────────
# Every size here, the width of the text column a line is fitted into
# (``CONTENT`` and ``ScrollBoard.FIGURE``), and the box a fixed board is scaled to
# fill (``fill_frame``) were scaled by the same factor after the course owner
# found the first render's characters too large. Change them together: a smaller
# font alone leaves the lines that fill the column at their old size, and a fixed
# board is scaled up to its box whatever font it was drawn with.
ROLES = {
    # ── header, identical on every board ──
    # The two header lines share one size. They are told apart by colour and
    # weight, not by size: the chapter name is bold and mint, the headline is
    # regular and white. A chapter name smaller than the prose it sits above
    # read as fine print next to the content.
    "chapter":       {"size": 30, "color": MINT, "weight": "BOLD"},
    "headline":      {"size": 30, "color": INK},
    # ── formulas: three levels, by what the formula is ──
    "statement":     {"size": 30, "color": INK},    # the theorem / the result
    "formula":       {"size": 28, "color": INK},    # a step in the argument
    "formula_small": {"size": 25, "color": INK},    # a supporting line, a sub-step
    "formula_tag":   {"size": 22, "color": MUTED},  # a label on a curve or axis
    # ── prose on the board ──
    "note":          {"size": 26, "color": MUTED},  # the one-line explanation
    "emphasis":      {"size": 26, "color": GOLD},   # the item the narration is on
    "warning":       {"size": 26, "color": CORAL},  # a condition that must hold
    "label":         {"size": 26, "color": MUTED},  # a name attached to an object
    "tag":           {"size": 26, "color": MUTED},  # a badge on a list item
    "kicker":        {"size": 30, "color": MINT},   # the series label on a title card
    "card_title":    {"size": 69, "color": INK},    # the lesson title on its opening and closing card
    "card_note":     {"size": 35, "color": MUTED},  # the question a lesson opens with, the line it closes on
}

# ── the header: the same on every board of every lesson ──────────────
# Distances are in Manim units from the frame edge. The frame is 14.222 x 8;
# these values put the chapter name and the headline at the same place on a
# scrolling proof board and on a fixed diagram board, so the title never jumps
# when the lesson changes chapter.
# Scene units per output pixel at the pipeline's 1920 × 1080 (frame height 8).
UNITS_PER_PIXEL = 8 / 1080

HEADER = {
    "inset": 0.75,         # left/right margin for the chapter, headline and ticks
    "chapter_y": 3.45,     # centre of the chapter label (frame top is +4)
    "headline_y": 2.9,     # centre of the headline
    "content_top": 2.3,     # nothing is drawn above this line
    "foot_y": -3.4,        # the hairline above the footer
    # The chapter progress: one bar cut into as many segments as the lesson has
    # chapters, each as long as its share of the running time. It runs along the
    # very bottom of the frame from edge to edge, so its length is the video's.
    "bar_width": 8 * 16 / 9,   # the frame's own width (frame height is 8)
    "bar_gap": 0.07,           # between two segments
    "bar_min": 0.10,           # a segment is never shorter than this, or it cannot be seen
    "bar_stroke": 4,
    "bar_pad": 0.14,           # paper band behind the bar: rows scrolling out pass behind it
    "bar_y": -4 + 4 * UNITS_PER_PIXEL / 2,   # flush with the bottom edge
}
# The content area: the part of the frame below the header that a board is
# laid out in and centred on. A board is drawn at the size its roles give it and
# is never enlarged to fill this area: smaller type is there to hold more of an
# argument on one page, so the lesson scrolls and flips less. A frame with room
# around its content is not a defect.
CONTENT = {
    "width": 11.2, "top": 1.79, "bottom": -2.79,
}
MAX_TEXT_WIDTH = CONTENT["width"]   # a wider line is scaled down, never clipped
CARD_WIDTH = CONTENT["width"]       # the title cards' column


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
    spec = {"font_size": ROLES[role]["size"], "color": ROLES[role]["color"]}
    if ROLES[role].get("weight"):       # Text takes a Pango weight; MathTex has none
        spec["weight"] = ROLES[role]["weight"]
    return spec


def fit(mobject, width: float = MAX_TEXT_WIDTH):
    """Scale a line down to the text column; the layout gate then sees it fit."""
    if mobject.width > width:
        mobject.scale_to_fit_width(width)
    return mobject


def _spacing_run(tex: str, end: int) -> int:
    """Absorb the TeX spacing commands that follow a part (``\\,``, ``\\;``…)."""
    while end < len(tex) and tex[end] == "\\" and end + 1 < len(tex) and tex[end + 1] in ",;!:":
        end += 2
    return end


def split_math(tex: str, parts=()):
    """Cut a formula into pieces that can be coloured and pointed at.

    Returns ``[(text, colour_or_None), …]`` whose texts join back to ``tex``.
    A cut is made at every occurrence of a term in ``IDENTITY`` (the piece gets
    that object's colour) and at every string in ``parts`` (a focus part; no
    colour of its own). Manim typesets the pieces as one document and keeps them
    as separate submobjects, so a cut inside a brace group or a ``\\left…\\right``
    pair leaves the spacing untouched and the piece is still colourable alone.
    """
    pieces = []         # [text, colour or None]
    pending = ""        # text since the last cut, not yet emitted

    def emit(text, colour=None):
        if text:
            pieces.append([text, colour])

    # A focus part ends where it ends: a cut is forced there even when no
    # identity term follows, so the part is a run of whole pieces and can be lit.
    forced = set()
    for part in parts:
        if part:
            found = tex.find(part)
            while found >= 0:
                forced.add(_spacing_run(tex, found + len(part)))
                found = tex.find(part, found + 1)

    index, length = 0, len(tex)
    while index < length:
        if index in forced:
            emit(pending)
            pending = ""
        # Identity terms and focus parts are tested before the escape branch:
        # both usually begin with a backslash command.
        hit = None
        for pattern, colour in _IDENTITY:
            match = pattern.match(tex, index)
            if match:
                hit = (match.end(), colour)
                break
        if hit is None:
            for part in parts:
                if part and tex.startswith(part, index):
                    hit = (_spacing_run(tex, index + len(part)), None)
                    break
        if hit is not None:
            if index and tex[index - 1] in "_^":
                # A term that is itself a subscript or a superscript (B_\varepsilon)
                # stays inside the group it belongs to: a cut right after _ or ^
                # hands Manim a piece with an empty script base, which LaTeX
                # cannot set.
                pending += tex[index]
                index += 1
                continue
            emit(pending)
            pending = ""
            emit(tex[index:hit[0]], hit[1])
            index = hit[0]
            continue
        if tex[index] == "\\":
            # A command word is skipped whole, so its letters are never read as
            # a variable (the f of \frac, the g of \geq).
            letters = re.match(r"[A-Za-z]+", tex[index + 1:])
            if letters:
                end = index + 1 + len(letters.group(0))
                pending += tex[index:end]
                index = end
                continue
            pending += tex[index:index + 2]
            index += 2
            continue
        pending += tex[index]
        index += 1
    emit(pending)

    # A focus part that is not a piece of its own (it sits inside a piece, or
    # the piece runs on past it) is cut out where it occurs.
    def alone(text, part):
        return text.startswith(part) and not text[_spacing_run(part, len(part)):]

    for part in parts:
        if not part or any(alone(text, part) for text, _ in pieces):
            continue
        for order, (text, colour) in enumerate(pieces):
            found = text.find(part)
            if found < 0:
                continue
            end = _spacing_run(text, found + len(part))
            replacement = [[text[found:end], colour]]
            if found:
                replacement.insert(0, [text[:found], colour])
            if end < len(text):
                replacement.append([text[end:], colour])
            pieces[order:order + 1] = replacement
            break
    return [(text, colour) for text, colour in pieces if text]


def math(tex: str, role: str = "formula", color=None, size=None, parts=()):
    """A formula with every known object in its own colour.

    ``color`` paints the whole formula one colour (a highlighted result); leave
    it out for an ordinary line of an argument. ``parts`` are focus parts to
    keep as separate submobjects.
    """
    from manim import MathTex

    pieces = split_math(tex, parts)
    row = MathTex(*[text for text, _ in pieces],
                  font_size=size or ROLES[role]["size"], color=color or ROLES[role]["color"])
    # Each piece is its own submobject: it can be coloured as an object and lit
    # on its own while the narration is on it.
    row.focus_pieces, row.piece_colors = [], []
    if len(row.submobjects) == len(pieces):
        row.focus_pieces = [text for text, _ in pieces]
        row.piece_colors = [piece.get_color() for piece in row.submobjects]
        if color is None:
            for piece, (_, own) in zip(row.submobjects, pieces):
                if own:
                    piece.set_color(own)
                    row.piece_colors[row.submobjects.index(piece)] = piece.get_color()
    return fit(row)


def progress_lengths(parts, units_per_pixel=None):
    """Width of each chapter's segment in the header's progress bar, in scene units.

    ``parts`` is the running time of every chapter, in order. A chapter gets that
    share of the bar's width, less the gaps between segments. A chapter too short
    to be seen keeps ``bar_min`` and the others give up the difference in
    proportion to their own time. Widths are rounded to whole pixels: a change
    smaller than a pixel cannot be seen, so it must not re-render the lesson.
    """
    units_per_pixel = units_per_pixel or UNITS_PER_PIXEL
    parts = [float(value) for value in parts]
    if not parts or any(value <= 0 for value in parts):
        raise ValueError(f"progress needs the running time of every chapter: {parts}")
    room = HEADER["bar_width"] - HEADER["bar_gap"] * (len(parts) - 1)
    if room <= HEADER["bar_min"] * len(parts):
        raise ValueError(f"the progress bar cannot show {len(parts)} chapters: widen HEADER['bar_width']")
    pinned = set()
    while True:
        free = [index for index in range(len(parts)) if index not in pinned]
        spare = room - HEADER["bar_min"] * len(pinned)
        share = sum(parts[index] for index in free)
        lengths = {index: HEADER["bar_min"] for index in pinned}
        lengths.update({index: parts[index] / share * spare for index in free})
        too_short = [index for index in free if lengths[index] < HEADER["bar_min"]]
        if not too_short:
            break
        pinned.update(too_short)
    # Round to whole pixels and hand the pixels left over to the segments with the
    # largest fractional part, so the bar keeps exactly its width.
    exact = [lengths[index] / units_per_pixel for index in range(len(parts))]
    pixels = [int(value) for value in exact]
    spare = int(round(room / units_per_pixel)) - sum(pixels)
    for index in sorted(range(len(parts)), key=lambda item: exact[item] - pixels[item], reverse=True)[:spare]:
        pixels[index] += 1
    return [value * units_per_pixel for value in pixels]


def progress_bar(progress):
    """The chapter progress along the very bottom edge of the frame, edge to edge.

    ``progress`` is what the pipeline measured for this render: ``segments``
    (one width per chapter, from ``progress_lengths``) and ``index`` (this
    shot's chapter, from 0). The bar has exactly one segment per chapter and
    each is as long as its share of the running time, so its total length is the
    video's length and a division between two segments is a chapter cut.
    Chapters reached so far, this one included, are mint and the rest are grey.

    A band of the paper colour sits behind the bar, so a row scrolling out of a
    board disappears behind it instead of showing through the gaps.
    """
    from manim import LEFT, RIGHT, Line, Rectangle, VGroup, config

    segments, index = list(progress["segments"]), progress["index"]
    if not segments or not -1 <= index < len(segments) or any(value <= 0 for value in segments):
        raise ValueError(f"progress needs one positive width per chapter and this shot's chapter: {progress}")
    pad = Rectangle(width=config.frame_width, height=HEADER["bar_pad"],
                   fill_color=PAPER, fill_opacity=1, stroke_width=0)
    pad.move_to([0, -config.frame_height / 2 + HEADER["bar_pad"] / 2, 0])
    ticks = VGroup(*(
        Line(LEFT * length / 2, RIGHT * length / 2, stroke_width=HEADER["bar_stroke"],
             color=MINT if position <= index else RULE)
        for position, length in enumerate(segments)
    )).arrange(RIGHT, buff=HEADER["bar_gap"]).move_to([0, HEADER["bar_y"], 0])
    return VGroup(pad, ticks)


# ── the header, drawn once for every scene type ──────────────────────
def header(chapter: str, headline: str, part: int, total: int, progress=None):
    """The pinned header as one VGroup: chapter, headline, progress bar.

    Every scene of every lesson draws its header through this function, so the
    title is in one place at one size whether the board is a fixed diagram, a
    3D plot or a scrolling proof. The caller adds it to the scene; a scrolling
    board re-centres it on the camera with ``HEADER``'s offsets.

    ``progress`` is what the pipeline measured for this render: ``segments``
    (one width per chapter, from ``progress_lengths``) and ``index`` (this
    shot's chapter, from 0). The bar itself is ``progress_bar``: it is part of
    the pinned group so that it stays on the bottom edge of the frame while a
    board scrolls.
    """
    from manim import LEFT, RIGHT, Line, Text, VGroup, config

    left, right = -config.frame_width / 2, config.frame_width / 2
    label = Text(chapter, font=CJK, **style("chapter")).move_to(
        [left + HEADER["inset"], HEADER["chapter_y"], 0], aligned_edge=LEFT)
    title = Text(headline, font=CJK, **style("headline")).move_to(
        [left + HEADER["inset"], HEADER["headline_y"], 0], aligned_edge=LEFT)
    title = fit(title, CONTENT["width"] - 3.2)
    if progress is None:
        raise ValueError("course_board progress is missing: the pipeline measures each chapter's "
                         "running time and passes it to the scene; a lesson cannot draw the header without it.")
    if len(progress["segments"]) != total or progress["index"] != part - 1:
        raise ValueError(f"{chapter}: progress has {len(progress['segments'])} segments for {total} chapters, "
                         f"and this shot is chapter {part} but progress says {progress['index'] + 1}.")
    bar = progress_bar(progress)
    foot = Line(
        [left + HEADER["inset"], HEADER["foot_y"], 0],
        [right - HEADER["inset"], HEADER["foot_y"], 0],
        color=RULE, stroke_width=1.2)
    chrome = VGroup(label, title, foot, bar)
    chrome.is_chrome = True
    return chrome


def fill_frame(scene, before, box=CONTENT):
    """Centre what a scene drew in the content area, at the size it was drawn.

    The name is kept for the scenes that call it. It used to enlarge a board until
    it filled the area; it no longer does. A board is shown at the size its roles
    give it, so a smaller type lets one page carry more of an argument, and a page
    with room around its content is acceptable. Only the centring remains: what a
    scene drew since ``before`` (a set of mobject ids) is moved to the centre of
    the content area. The header is not part of the group and stays where it is.
    """
    from manim import VGroup, VMobject

    content = [mobject for mobject in scene.mobjects
               if id(mobject) not in before and not getattr(mobject, "is_chrome", False)
               and isinstance(mobject, VMobject)]
    if not content:
        return None
    group = VGroup(*content)
    if group.width < 1e-6 and group.height < 1e-6:
        return group
    group.move_to([0, (box["top"] + box["bottom"]) / 2, 0])
    return group
