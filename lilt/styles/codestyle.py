"""Codestyle and Codestyle Visual: lyrics typed as syntax-coloured code behind a red cursor."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QRadialGradient

from ..geometry import clamp, seeded
from ..lyrics import LyricLine, Word
from ..theme import monospace_font, with_alpha
from ..word_icons import SHARED_WORD_ICONS, draw_vector_icon

FIRST_PERSON_WORDS: set[str] = {
    "i", "im", "i'm", "ive", "i've", "id", "i'd", "ill", "i'll", "me", "my",
}
OTHER_PERSON_WORDS: set[str] = {
    "you", "youre", "you're", "your", "youve", "you've", "youll", "you'll", "u", "ur",
    "she", "shes", "she's", "he", "hes", "he's", "her", "him",
}


class CodeRole(Enum):
    IDENTIFIER = "identifier"
    KEYWORD = "keyword"
    ACCENT = "accent"
    PAYLOAD = "payload"
    PUNCT = "punct"
    COMMENT = "comment"

    @property
    def color(self) -> QColor:
        c = QColor()
        if self == CodeRole.IDENTIFIER:
            c.setRgbF(0.55, 0.65, 1.0, 1.0)
        elif self == CodeRole.KEYWORD:
            c.setRgbF(1.0, 0.23, 0.19, 1.0)
        elif self == CodeRole.ACCENT:
            c.setRgbF(1.0, 0.65, 0.32, 1.0)
        elif self == CodeRole.PAYLOAD:
            c.setRgbF(1.0, 1.0, 1.0, 1.0)
        elif self == CodeRole.PUNCT:
            c.setRgbF(0.55, 0.65, 1.0, 0.75)
        else:
            c.setRgbF(0.62, 0.65, 0.70, 0.85)
        return c


@dataclass
class CodeGlyph:
    character: str
    role: CodeRole
    reveal_at: float


@dataclass
class CodeChunk:
    glyphs: list[CodeGlyph]
    words: list[Word]
    start: float
    caption: str | None
    seed: int


def typing_span(word: Word) -> float:
    return min(max(word.end - word.start, 0.01), 0.45)


def code_chunks(line: LyricLine) -> list[CodeChunk]:
    """Splits a line into chunks of at most 3 words, as evenly as possible."""
    words = [w for w in line.words if w.text]
    if not words:
        return []
    count = (len(words) + 2) // 3
    chunks: list[CodeChunk] = []
    nxt = 0
    for c in range(count):
        size = (len(words) - nxt) // (count - c)
        sl = words[nxt : nxt + size]
        nxt += size
        chunks.append(_build_chunk(sl, is_last_in_line=(c == count - 1)))
    return chunks


def _build_chunk(words: list[Word], is_last_in_line: bool) -> CodeChunk:
    start = words[0].start
    seed = int(start * 1000)
    glyphs: list[CodeGlyph] = []

    def emit_word(text: str, role: CodeRole, word: Word) -> None:
        span = typing_span(word)
        n = max(len(text), 1)
        for k, ch in enumerate(text):
            at = word.start + span * float(k + 1) / float(n)
            glyphs.append(CodeGlyph(character=ch, role=role, reveal_at=at))

    def emit_mark(text: str, role: CodeRole, at: float) -> None:
        for ch in text:
            glyphs.append(CodeGlyph(character=ch, role=role, reveal_at=at))

    lowered = [w.text.lower() for w in words]
    caption: str | None = None

    if seeded(seed, 1) < 0.12:
        emit_mark("// ", CodeRole.COMMENT, start)
        for i, word in enumerate(words):
            if i > 0:
                emit_mark(" ", CodeRole.COMMENT, word.start)
            emit_word(lowered[i], CodeRole.COMMENT, word)
    else:
        wrap_last = len(words) > 1 and seeded(seed, 2) < 0.5
        for i, word in enumerate(words):
            if i > 0:
                emit_mark(".", CodeRole.PUNCT, word.start)
            is_last = i == len(words) - 1
            if is_last and wrap_last:
                emit_mark("(", CodeRole.PUNCT, word.start)
                emit_word(lowered[i], CodeRole.PAYLOAD, word)
                emit_mark(")", CodeRole.PUNCT, word.start + typing_span(word))
            else:
                bare = "".join(ch for ch in lowered[i] if ch.isalpha() or ch == "'")
                if bare in FIRST_PERSON_WORDS:
                    role = CodeRole.KEYWORD
                elif bare in OTHER_PERSON_WORDS:
                    role = CodeRole.ACCENT
                else:
                    role = CodeRole.IDENTIFIER
                emit_word(lowered[i], role, word)
        if is_last_in_line and seeded(seed, 3) < 0.65:
            last = words[-1]
            emit_mark(";", CodeRole.PUNCT, last.start + typing_span(last))

    if is_last_in_line and seeded(seed, 4) < 0.22:
        minute = 1 + int(seeded(seed, 5) * 4)
        second = int(seeded(seed, 6) * 60)
        caption = f"seen {minute}:{second:02d} am"

    return CodeChunk(glyphs=glyphs, words=words, start=start, caption=caption, seed=seed)


class CodePainter:
    """Faithful port of Lilt's CodePainter."""

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        clock: float,
        lyric_scale: float,
        with_icons: bool = False,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.clock = clock
        self.lyric_scale = lyric_scale
        self.with_icons = with_icons
        self.cursor_color = QColor()
        self.cursor_color.setRgbF(1.0, 0.16, 0.13, 1.0)

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        vis = self._visible_chunks()
        if vis is None:
            return
        previous, current = vis

        longest = max(len(previous.glyphs) if previous else 0, len(current.glyphs), 12)
        font_size = min(height * 0.06 * self.lyric_scale, width * 0.8 / (longest * 0.6))
        qf = monospace_font(font_size)
        fm = QFontMetricsF(qf)
        char_width = max(fm.horizontalAdvance("M"), font_size * 0.6)

        row_gap = font_size * 1.48
        middle = height / 2.0

        if previous is not None:
            painter.save()
            painter.setOpacity(0.45)
            self._draw_row(previous, painter, width, height, middle - row_gap / 2.0, qf, font_size, char_width, False)
            painter.restore()

        self._draw_row(
            current,
            painter,
            width,
            height,
            middle if previous is None else middle + row_gap / 2.0,
            qf,
            font_size,
            char_width,
            True,
        )

    def _visible_chunks(self) -> tuple[CodeChunk | None, CodeChunk] | None:
        all_chunks: list[CodeChunk] = []
        current_index: int | None = None
        for line in self.lines:
            if not line.words or line.words[0].start > self.song_time + 5.0:
                break
            for chunk in code_chunks(line):
                all_chunks.append(chunk)
                if chunk.start <= self.song_time:
                    current_index = len(all_chunks) - 1
        if current_index is None:
            return None
        prev = all_chunks[current_index - 1] if current_index > 0 else None
        return (prev, all_chunks[current_index])

    def _draw_row(
        self,
        chunk: CodeChunk,
        painter: QPainter,
        width: float,
        height: float,
        y: float,
        qf,
        font_size: float,
        char_width: float,
        is_current: bool,
    ) -> None:
        p = clamp((self.song_time - chunk.start) / 0.24)
        settle = (1.0 - p) ** 3
        side = -1.0 if seeded(chunk.seed, 7) < 0.5 else 1.0
        h = height * 0.5
        dx = (
            0.46 * h * 0.35 * side * settle
            + 0.032 * h * math.sin(0.31 * self.clock)
            + 0.045 * h * (2.0 * seeded(chunk.seed, 8) - 1.0)
        )
        dy = 0.46 * h * settle + 0.032 * h * math.sin(0.31 * self.clock * 0.73 + 1.7)
        tilt = 4.0 * side * settle + 2.6 * (2.0 * seeded(chunk.seed, 9) - 1.0) + 2.8 * math.sin(0.23 * self.clock)
        pop = 1.1 if self.song_time < chunk.start else 1.0 + 0.1 * math.exp(-(self.song_time - chunk.start) / 0.32)

        painter.save()
        painter.translate(width / 2.0 + dx, y + dy)
        painter.rotate(tilt)
        painter.scale(pop, pop)

        row_w = len(chunk.glyphs) * char_width
        x = -row_w / 2.0
        if self.with_icons:
            self._draw_icon(chunk, painter, x - font_size * 0.3, font_size)

        cursor_x = x
        typing = False
        painter.setFont(qf)

        for glyph in chunk.glyphs:
            age = self.song_time - glyph.reveal_at
            if age < 0.0:
                x += char_width
                continue
            scale = 1.0 + 0.42 * math.exp(-age / 0.1) * math.cos(20.0 * age)
            glow_r = font_size * 0.32 * (1.0 + 1.4 * math.exp(-age / 0.14))
            col = glyph.role.color

            painter.save()
            painter.translate(x + char_width / 2.0, 0.0)
            painter.scale(scale, scale)

            # Soft radial glow behind each newly typed letter
            if glow_r > 1.0:
                grad = QRadialGradient(0.0, 0.0, glow_r)
                grad.setColorAt(0.0, with_alpha(col, 0.32))
                grad.setColorAt(1.0, with_alpha(col, 0.0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(grad)
                painter.drawEllipse(QPointF(0.0, 0.0), glow_r, glow_r)

            box = QRectF(-char_width, -font_size * 0.75, char_width * 2.0, font_size * 1.5)
            painter.setPen(col)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, glyph.character)
            painter.restore()

            x += char_width
            cursor_x = x
            if age < 0.45:
                typing = True

        if is_current:
            blink_on = math.sin(2.0 * math.pi * self.clock * 1.1) > 0.0
            cursor_opacity = 1.0 if typing else (1.0 if blink_on else 0.12)
            cursor = QRectF(cursor_x + char_width * 0.08, -font_size * 0.54, char_width * 0.55, font_size * 1.08)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(with_alpha(self.cursor_color, cursor_opacity))
            painter.drawRoundedRect(cursor, char_width * 0.12, char_width * 0.12)
            self._draw_caption(chunk, painter, row_w, font_size)

        painter.restore()

    def _draw_icon(self, chunk: CodeChunk, painter: QPainter, x: float, font_size: float) -> None:
        if seeded(chunk.seed, 10) >= 0.5:
            return
        sung = [w for w in chunk.words if w.start <= self.song_time]
        picked_word = None
        picked_symbol = None
        for w in reversed(sung):
            sym = SHARED_WORD_ICONS.symbol(w.text)
            if sym:
                picked_word = w
                picked_symbol = sym
                break
        if picked_word is None or picked_symbol is None:
            return

        age = max(0.0, self.song_time - picked_word.start)
        spring = 1.0 - math.exp(-age / 0.1) * math.cos(14.0 * age)
        painter.save()
        painter.translate(x - font_size * 0.5, 0.0)
        painter.rotate(-14.0 * math.exp(-age / 0.15))
        painter.scale(max(0.1, spring), max(0.1, spring))
        draw_vector_icon(painter, picked_symbol, QPointF(0.0, 0.0), font_size, CodeRole.ACCENT.color)
        painter.restore()

    def _draw_caption(self, chunk: CodeChunk, painter: QPainter, row_w: float, font_size: float) -> None:
        if not chunk.caption:
            return
        active_line = None
        for line in self.lines:
            if line.words and line.words[0].start <= self.song_time:
                active_line = line
        if active_line is None or not active_line.words:
            return
        last_word = active_line.words[-1]
        if self.song_time < last_word.start:
            return
        alpha = 0.8 * clamp((self.song_time - last_word.start) / 0.3)
        painter.save()
        painter.setOpacity(alpha)
        cap_font = monospace_font(font_size * 0.36)
        painter.setFont(cap_font)
        painter.setPen(CodeRole.COMMENT.color)
        fm = QFontMetricsF(cap_font)
        cw = fm.horizontalAdvance(chunk.caption)
        ch = fm.height()
        painter.drawText(
            QRectF(row_w / 2.0 - cw, font_size * 0.9, cw, ch),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            chunk.caption,
        )
        painter.restore()
