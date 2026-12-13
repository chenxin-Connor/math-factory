"""Static layout check for full-frame Manim shots.

Runs each shot's construct() with every animation jumped to its end state, so the
scene graph can be inspected without rendering a single frame. Reports text pairs
that overlap, text that collides with a stroked container, and text outside the
frame. This is the render-free check that catches the layout bugs eyeballing a
contact sheet tends to miss.
"""
import importlib.util
import json
import logging
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

from manim import config, Line, MathTex, RoundedRectangle, Text, VMobject  # noqa: E402

config.disable_caching = True
logging.disable(logging.CRITICAL)

# Manim frame is 14.222 x 8 units; keep a margin so nothing touches the edge.
MARGIN = 0.12


def _load_scene_module(path):
    spec = importlib.util.spec_from_file_location("layout_qc_scenes", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _final_state(scene):
    """Replay construct() with each animation jumped to alpha=1."""
    original_play = scene.play

    def play(*animations, **kwargs):
        scene.compile_animation_data(*animations, **kwargs)
        scene.begin_animations()
        for animation in scene.animations:
            animation.interpolate(1)
            animation.clean_up_from_scene(scene)
        scene.renderer.time += scene.duration

    scene.play = play
    scene.wait = lambda *args, **kwargs: None
    scene.render = lambda *args, **kwargs: None
    scene.renderer.time = 10 ** 9  # cue() never blocks
    try:
        scene.construct()
    finally:
        scene.play = original_play
    # Pinned chrome (chapter label, progress ticks) is positioned by updaters,
    # which only run during playback. Run them once so the checked picture is the
    # picture the viewer sees.
    for _ in range(2):
        for mobject in scene.mobjects:
            for updater in getattr(mobject, "updaters", []):
                updater(mobject)


def _texts(mobject, out):
    """Every text on the board: Chinese prose and LaTeX alike.

    The gate used to collect ``Text`` only, so two formulas laid over each other
    passed it as "0 problems". A formula cut into coloured pieces is still one
    line: it is checked whole.
    """
    if isinstance(mobject, (Text, MathTex)):
        out.append(mobject)
        return
    for child in getattr(mobject, "submobjects", []):
        _texts(child, out)


def _containers(mobject, out):
    if isinstance(mobject, (Line, RoundedRectangle)):
        out.append(mobject)
        return
    for child in getattr(mobject, "submobjects", []):
        _containers(child, out)


def _label(mobject):
    """What a text object says, for the report."""
    if isinstance(mobject, Text):
        return mobject.text
    return getattr(mobject, "tex_string", "")


def _box(mobject):
    left, right = mobject.get_left()[0], mobject.get_right()[0]
    bottom, top = mobject.get_bottom()[1], mobject.get_top()[1]
    return left, right, bottom, top


def _overlap(a, b):
    return min(a[1], b[1]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[2], b[2])


def check_shot(shot, module_path):
    """Return a list of layout problems for one shot."""
    module = _load_scene_module(module_path)
    shot = {**shot, "cue_timing": [{"from": cue["from"], "frames": cue["frames"]} for cue in shot["voiceCues"]]}
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "shot.json"
        config_path.write_text(json.dumps(shot), encoding="utf-8")
        os.environ["LESSON_SHOT"] = str(config_path)
        scene_class = getattr(module, shot.get("manim_scene", "LessonMotion"))
        scene = scene_class()
        _final_state(scene)

    # A moving-camera scene (the scrolling proof board) shows only part of a tall
    # board at a time, so the frame is the camera frame, not the canvas.
    camera_frame = getattr(getattr(scene, "camera", None), "frame", None)
    if camera_frame is not None:
        left, bottom, right, top = camera_frame.get_left()[0], camera_frame.get_bottom()[1], \
            camera_frame.get_right()[0], camera_frame.get_top()[1]
    else:
        left, right = -config.frame_width / 2, config.frame_width / 2
        bottom, top = -config.frame_height / 2, config.frame_height / 2

    texts, containers = [], []
    for mobject in scene.mobjects:
        _texts(mobject, texts)
        _containers(mobject, containers)

    problems = []
    def faded(mobject):
        return max(getattr(mobject, "fill_opacity", 1) or 0,
                   getattr(mobject, "stroke_opacity", 1) or 0) < 0.3

    boxes = [(_label(t).replace("\n", " "), _box(t), faded(t)) for t in texts]
    for i in range(len(boxes)):
        label_a, a, faded_a = boxes[i]
        # A row faded out by the scrolling board is intentionally off the frame.
        if not faded_a and (a[0] < left + MARGIN or a[1] > right - MARGIN
                          or a[2] < bottom + MARGIN or a[3] > top - MARGIN):
            problems.append({"kind": "out-of-frame", "a": label_a[:40]})
        for j in range(i + 1, len(boxes)):
            label_b, b, faded_b = boxes[j]
            if faded_a or faded_b:
                continue
            ox, oy = _overlap(a, b)
            if ox > 0.03 and oy > 0.03:
                problems.append({"kind": "text-overlap", "a": label_a[:40], "b": label_b[:40],
                                 "ox": round(float(ox), 3), "oy": round(float(oy), 3)})
    for label, tb, faded_text in boxes:
        if faded_text:
            continue
        for container in containers:
            if not container.get_stroke_width() or container.get_stroke_width() < 1:
                continue
            cb = _box(container)
            inside = tb[0] >= cb[0] and tb[1] <= cb[1] and tb[2] >= cb[2] and tb[3] <= cb[3]
            if inside:
                continue
            ox, oy = _overlap(tb, cb)
            if ox > 0.05 and oy > 0.05:
                problems.append({"kind": "text-box-overlap", "a": label[:40],
                                 "ox": round(float(ox), 3), "oy": round(float(oy), 3)})
    if type(scene).__name__ == "ThreeDScene" or hasattr(scene, "camera") and getattr(scene.camera, "get_phi", None):
        return problems     # a 3D scene is judged on its rendered frames
    span = _content_span(scene, (left, bottom, right, top))
    if span is not None:
        width = (right - left)
        height = (top - bottom)
        across = (span[1] - span[0]) / width
        upward = (span[3] - span[2]) / height
        if max(across, upward) < FILL:
            problems.append({"kind": "underfills-frame", "a": f"{label_of(scene)[:40]}",
                             "width": round(float(across), 2), "height": round(float(upward), 2)})
    return problems


# The content of a board must fill at least one dimension of the content box:
# a small object in an empty frame is the clearest sign of a board that was laid
# out but not designed. The box is ``tokens.CONTENT``; when its size changes this
# number must follow (``selftest`` checks it).
FILL = 0.57      # = the content box's height (1.79 + 2.79) over the frame's height (8)


def _leaves(mobject, out, hidden):
    """Drawn shapes of the board, ignoring the header and the canvas."""
    if getattr(mobject, "is_chrome", False) or hidden(mobject):
        return
    if isinstance(mobject, VMobject) and mobject.get_num_points() and not mobject.submobjects:
        out.append(mobject)
        return
    for child in getattr(mobject, "submobjects", []):
        _leaves(child, out, hidden)


def _opacity(mobject, attribute):
    """An opacity as one number, whether Manim stores it as a float or a list."""
    import numpy as np

    value = getattr(mobject, attribute, None)
    if value is None:
        return 1.0
    return float(np.max(np.ravel(value)))


def _hidden(mobject):
    return max(_opacity(mobject, "fill_opacity"), _opacity(mobject, "stroke_opacity")) < 0.3


def _content_span(scene, frame):
    left, bottom, right, top = frame
    out = []
    for mobject in scene.mobjects:
        _leaves(mobject, out, _hidden)
    xs, ys = [], []
    for leaf in out:
        x0, x1 = max(leaf.get_left()[0], left), min(leaf.get_right()[0], right)
        y1, y0 = min(leaf.get_top()[1], top), max(leaf.get_bottom()[1], bottom)
        if x1 > x0 and y1 > y0:
            xs += [x0, x1]
            ys += [y0, y1]
    if not xs:
        return None
    return min(xs), max(xs), min(ys), max(ys)


def label_of(scene):
    shot = getattr(scene, "shot", {})
    return shot.get("id", shot.get("headline", ""))


def layout_check(spec, timing):
    """Check every full-frame Manim shot in a built timeline."""
    shots = [shot for shot in timing["shots"] if shot.get("manim_full_frame")]
    if not shots:
        return {"shots_checked": 0, "problems": []}
    from pipeline import CODE

    problems = []
    for shot in shots:
        module = shot.get("manim_module")
        shared = shot.get("manim_shared")
        if module:
            path = (spec.parent / module).resolve()
        elif shared:
            path = CODE / "manim" / shared
        else:
            path = CODE / "manim/lesson.py"
        try:
            found = check_shot(shot, path)
        except Exception as error:  # a broken scene should fail the gate, not pass it
            found = [{"kind": "scene-error", "a": f"{type(error).__name__}: {error}"}]
        problems.extend({"shot": shot["id"], **item} for item in found)
    return {"shots_checked": len(shots), "problems": problems}
