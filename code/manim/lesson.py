"""Default Manim visual for demonstrating a change in grouped objects."""
import json
import os
from pathlib import Path

from manim import DOWN, Dot, FadeIn, Scene, Text, VGroup, config


class GroupedObjects(Scene):
    def construct(self):
        shot = json.loads(Path(os.environ["LESSON_SHOT"]).read_text(encoding="utf-8"))
        self.camera.background_color = "#101825"
        headline = Text(shot["headline"], font="PingFang SC", font_size=48, color="#edf4ff")
        if headline.width > 12:
            headline.scale_to_fit_width(12)
        dots = VGroup(
            *(Dot(radius=0.24, color="#70d8ba") for _ in range(shot["visual"]["count"]))
        ).arrange(buff=0.55).move_to(DOWN * 0.45)
        headline.next_to(dots, -DOWN, buff=0.8)
        fps = int(config.frame_rate)
        duration = shot["frames"] / fps
        self.add(headline)
        self.play(FadeIn(dots, shift=DOWN * 0.15), run_time=min(0.65, duration / 2))
        # Use renderer time so Manim frame rounding does not accumulate.
        remaining = duration - self.renderer.time
        if remaining >= 1 / fps:
            self.wait(remaining)
