"""Style registry and unified draw dispatcher for all 18 Lilt animation styles."""

from __future__ import annotations

from enum import Enum

from PySide6.QtGui import QPainter

from ..lyrics import LyricLine
from ..theme import LyricColors, LyricFont
from .branches import BranchesPainter, WebPainter
from .classic import (
    AppleMusicPainter,
    CinemaPainter,
    KaraokePainter,
    MinimalPainter,
    SpotifyPainter,
)
from .codestyle import CodePainter
from .constellation import ConstellationPainter, LayoutCache
from .fisheye import FisheyePainter
from .modern import KineticPainter, NeonPainter, TypewriterPainter, WavePainter
from .wall import WallPainter


class LyricStyle(str, Enum):
    # Original 9 Lilt/Verci styles
    CONSTELLATION = "Constellation"
    SHIP = "Ship"
    VISUAL = "Visual"
    FISHEYE = "Fisheye"
    FISHEYE_VISUAL = "Fisheye Visual"
    CODESTYLE = "Codestyle"
    CODESTYLE_VISUAL = "Codestyle Visual"
    BRANCHES = "Branches"
    WEB = "Web"
    # Everyday / Classic styles
    APPLE_MUSIC = "Apple Music"
    SPOTIFY = "Spotify"
    MINIMAL = "Minimal"
    KARAOKE = "Karaoke"
    CINEMA = "Cinema"
    # Modern / Expressive styles
    KINETIC = "Kinetic"
    NEON = "Neon"
    WAVE = "Wave"
    TYPEWRITER = "Typewriter"

    @classmethod
    def from_name(cls, name: str) -> "LyricStyle":
        low = name.strip().lower()
        for item in cls:
            if item.value.lower() == low:
                return item
        return cls.CONSTELLATION


ALL_STYLES: list[LyricStyle] = list(LyricStyle)


def draw_style(
    style: LyricStyle,
    painter: QPainter,
    width: float,
    height: float,
    lines: list[LyricLine],
    song_time: float,
    clock: float,
    colors: LyricColors,
    font: LyricFont,
    lyric_scale: float,
    layout_cache: LayoutCache,
) -> None:
    if style == LyricStyle.CONSTELLATION:
        ConstellationPainter(lines, song_time, clock, colors, font, lyric_scale, layout_cache).draw(painter, width, height)
    elif style == LyricStyle.SHIP:
        WallPainter(lines, song_time, clock, colors, font, lyric_scale, sway=1.0, with_icons=False).draw(painter, width, height)
    elif style == LyricStyle.VISUAL:
        WallPainter(lines, song_time, clock, colors, font, lyric_scale, sway=0.5, with_icons=True).draw(painter, width, height)
    elif style == LyricStyle.FISHEYE:
        FisheyePainter(lines, song_time, colors, font, lyric_scale, with_icons=False).draw(painter, width, height)
    elif style == LyricStyle.FISHEYE_VISUAL:
        FisheyePainter(lines, song_time, colors, font, lyric_scale, with_icons=True).draw(painter, width, height)
    elif style == LyricStyle.CODESTYLE:
        CodePainter(lines, song_time, clock, lyric_scale, with_icons=False).draw(painter, width, height)
    elif style == LyricStyle.CODESTYLE_VISUAL:
        CodePainter(lines, song_time, clock, lyric_scale, with_icons=True).draw(painter, width, height)
    elif style == LyricStyle.BRANCHES:
        BranchesPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.WEB:
        WebPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.APPLE_MUSIC:
        AppleMusicPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.SPOTIFY:
        SpotifyPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.MINIMAL:
        MinimalPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.KARAOKE:
        KaraokePainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.CINEMA:
        CinemaPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.KINETIC:
        KineticPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.NEON:
        NeonPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.WAVE:
        WavePainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
    elif style == LyricStyle.TYPEWRITER:
        TypewriterPainter(lines, song_time, clock, colors, font, lyric_scale).draw(painter, width, height)
