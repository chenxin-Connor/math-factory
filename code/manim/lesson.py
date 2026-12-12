"""Default Manim visual for demonstrating a change in grouped objects."""
import json
import os
import subprocess
from pathlib import Path

from manim import DOWN, Dot, FadeIn, Scene, Text, VGroup, config

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from tokens import MINT, PAPER, header, style  # noqa: E402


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


class GroupedObjects(Scene):
    def construct(self):
        shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.camera.background_color = PAPER
        headline = Text(shot["headline"], font=_available("Noto Sans CJK SC", "Noto Sans"), **style("headline"))
        dots = VGroup(
            *(Dot(radius=0.24, color=MINT) for _ in range(shot["visual"]["count"]))
        ).arrange(buff=0.55).move_to(DOWN * 0.45)
        headline.next_to(dots, -UP, buff=0.8)
        fps = int(config.frame_rate)
        duration = shot["frames"] / fps
        self.add(headline)
        self.play(FadeIn(dots, shift=DOWN * 0.15), run_time=min(0.65, duration / 2))
        # Use renderer time so Manim frame rounding does not accumulate.
        remaining = duration - self.renderer.time
        if remaining >= 1 / fps:
            self.wait(remaining)
