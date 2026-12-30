"""Self-test suite (--selftest) and headless frame renderer (--preview)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from .geometry import segment_hits_rect, segments_cross
from .lyrics import LyricLine, Lyrics, estimate_words, parse_lrc, parse_time, parse_ttml, unescape_html
from .styles import LyricStyle, draw_style
from .styles.constellation import LayoutCache
from .theme import AlbumPalette, LyricColors, LyricFont, Theme, color_from_hex, hex_from_color
from .word_icons import SHARED_WORD_ICONS


SAMPLE_LINES: list[str] = [
    "we drew the stars ourselves out of nothing",
    "and named them after everyone we never got to meet",
    "you are the poison (ooh) the cure",
    "we were never meant to",
    "hold on (hold on) hold on to me",
    "every light in the city went out at once",
]


def sample_lyrics() -> Lyrics:
    lines: list[LyricLine] = []
    for i, text in enumerate(SAMPLE_LINES):
        start = float(i) * 3.0
        lines.append(LyricLine(start=start, end=start + 3.0, words=estimate_words(text, start, start + 3.0)))
    return Lyrics(lines=lines, word_timed=True)


def run_selftest() -> None:
    ttml = """
    <tt xmlns="http://www.w3.org/ns/ttml"><body><div>
    <p begin="1.0" end="3.0"><span begin="1.0" end="1.4">Hel</span><span begin="1.4" end="1.8">lo</span> <span begin="2.0" end="3.0">world</span></p>
    <p begin="1:02.5" end="1:04.5">two words</p>
    </div></body></tt>
    """
    lyrics = parse_ttml(ttml)
    assert len(lyrics.lines) == 2, f"expected 2 lines, got {len(lyrics.lines)}"
    assert lyrics.word_timed, "first line has timed spans"

    first = lyrics.lines[0].words
    assert [w.text for w in first] == ["Hello", "world"], f"syllables should join: {[w.text for w in first]}"
    assert first[0].start == 1.0 and first[0].end == 1.8, "joined word keeps first start and last end"

    second = lyrics.lines[1]
    assert second.start == 62.5, "1:02.5 is 62.5 seconds"
    assert len(second.words) == 2 and abs(second.words[0].end - 63.25) < 0.001, "3 of 8 letters gets 3/8 of 2 s"

    assert unescape_html("&lt;p&gt;Rock &amp;amp; Roll&lt;/p&gt;") == "<p>Rock &amp; Roll</p>", "unescape once"
    assert hex_from_color(color_from_hex("#FF336680")) == "#FF336680", "hex colour round trip"

    palette = AlbumPalette.from_hexes(["09161d", "d2d0c0", "2aa198"])
    assert palette is not None and AlbumPalette.from_hexes([]) is None, "palette from swatches, None from empty"

    assert segments_cross(QPointF(0, 0), QPointF(10, 10), QPointF(0, 10), QPointF(10, 0)), "an X crosses"
    assert not segments_cross(QPointF(0, 0), QPointF(10, 0), QPointF(0, 5), QPointF(10, 5)), "parallel lines do not"
    assert segment_hits_rect(QPointF(-5, 5), QPointF(15, 5), QRectF(0, 0, 10, 10)), "line through box hits it"

    assert SHARED_WORD_ICONS.symbol("hearts") is not None, "a plain noun finds a symbol"
    assert SHARED_WORD_ICONS.symbol("the") is None, "filler words get no icon"

    lrc = parse_lrc(
        "[00:01.00]first light\n"
        "[00:03.00][00:09.00]again\n"
        "[00:05.00]\n"
        "[00:06.00]<00:06.00>one <00:06.50>two"
    )
    assert len(lrc.lines) == 4, f"expected 4 sung lines, got {len(lrc.lines)}"
    assert len(lrc.lines[0].words) == 2 and lrc.lines[0].words[0].start == 1.0, "plain line spread over its words"
    assert lrc.word_timed and lrc.lines[2].words[1].start == 6.5, "enhanced tags give real word times"
    assert parse_time("00:00:10.050") == 10.05 and parse_time("12.3s") == 12.3, "time formats"

    print("selftest ok")


def render_preview(
    path: str,
    song_time: float = 5.5,
    width: int = 1512,
    height: int = 982,
    style: LyricStyle = LyricStyle.CONSTELLATION,
) -> None:
    lyrics = sample_lyrics()
    if style == LyricStyle.CONSTELLATION:
        colors = LyricColors(
            text=color_from_hex(Theme.default_text),
            highlight=color_from_hex(Theme.default_highlight),
            secondary=color_from_hex(Theme.default_secondary),
        )
    else:
        hl = QColor()
        hl.setRgbF(0.85, 0.30, 0.50, 1.0)
        colors = LyricColors(
            text=color_from_hex(Theme.default_text),
            highlight=hl,
            secondary=color_from_hex(Theme.default_secondary),
        )

    img = QImage(int(width), int(height), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.black)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    draw_style(
        style=style,
        painter=painter,
        width=float(width),
        height=float(height),
        lines=lyrics.lines,
        song_time=song_time,
        clock=0.0 if style == LyricStyle.CONSTELLATION else song_time,
        colors=colors,
        font=LyricFont.SANS,
        lyric_scale=1.0,
        layout_cache=LayoutCache(),
    )
    painter.end()

    if img.save(path, "PNG"):
        print(f"wrote {path}")
    else:
        raise RuntimeError(f"failed to write {path}")
