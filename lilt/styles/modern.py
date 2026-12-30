"""Modern & expressive styles: Kinetic, Neon, Wave, and Typewriter."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPen,
    QRadialGradient,
)

from ..geometry import clamp, landing_kick, smoothstep
from ..lyrics import LyricLine
from ..theme import LyricColors, LyricFont, monospace_font, with_alpha
from .classic import _current_line_index, _wrap_words


class KineticPainter:
    """Bold centered kinetic typography: words pop in with crisp impact and accent highlight."""

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        clock: float,
        colors: LyricColors,
        font: LyricFont,
        lyric_scale: float,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.clock = clock
        self.colors = colors
        self.font = font
        self.lyric_scale = lyric_scale

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        if not self.lines:
            return
        cur = _current_line_index(self.lines, self.song_time)
        if cur < 0:
            return
        line = self.lines[cur]
        if not line.words or self.song_time > line.words[-1].end + 1.5:
            return

        size = clamp(height * 0.078 * self.lyric_scale, 26.0, 90.0)
        qf = self.font.qfont(size, QFont.Weight.ExtraBold)
        fm = QFontMetricsF(qf)
        max_w = width * 0.82
        line_h = fm.height() * 1.12
        rows = _wrap_words(line.words, fm, max_w)
        total_h = len(rows) * line_h
        top_y = height / 2.0 - total_h / 2.0

        space_w = fm.horizontalAdvance(" ")
        row_y = top_y
        for row in rows:
            row_w = sum(fm.horizontalAdvance(w.text.upper()) for w in row) + space_w * max(0, len(row) - 1)
            x = (width - row_w) / 2.0
            for w in row:
                txt = w.text.upper()
                ww = fm.horizontalAdvance(txt)
                age = self.song_time - w.start
                if age < 0.0:
                    x += ww + space_w
                    continue
                active = self.song_time < w.end + 0.15
                scale = 1.0 + 0.22 * math.exp(-age / 0.11) * math.cos(16.0 * age)
                slide_y = (1.0 - smoothstep(age / 0.16)) * 18.0
                alpha = clamp(age / 0.10)

                painter.save()
                painter.setOpacity(alpha)
                painter.translate(x + ww / 2.0, row_y + line_h / 2.0 + slide_y)
                painter.scale(scale, scale)
                painter.setFont(qf)
                painter.setPen(self.colors.highlight if active else self.colors.text)
                painter.drawText(QRectF(-ww / 2.0 - 4, -line_h / 2.0, ww + 8, line_h), Qt.AlignmentFlag.AlignCenter, txt)
                painter.restore()
                x += ww + space_w
            row_y += line_h


class NeonPainter:
    """Glowing synthwave neon lyrics with layered bloom and faint horizon grid."""

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        clock: float,
        colors: LyricColors,
        font: LyricFont,
        lyric_scale: float,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.clock = clock
        self.colors = colors
        self.font = font
        self.lyric_scale = lyric_scale

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        # Faint perspective horizon grid in the lower third
        horizon = height * 0.68
        grid_col = with_alpha(self.colors.highlight, 0.10)
        painter.setPen(QPen(grid_col, 1.0))
        for i in range(1, 7):
            t = (i / 6.0) ** 1.7
            y = horizon + (height - horizon) * t
            painter.drawLine(QPointF(0, y), QPointF(width, y))
        cx = width / 2.0
        for s in range(-6, 7):
            painter.drawLine(QPointF(cx + s * width * 0.04, horizon), QPointF(cx + s * width * 0.18, height))

        if not self.lines:
            return
        cur = _current_line_index(self.lines, self.song_time)
        if cur < 0:
            return
        line = self.lines[cur]
        if not line.words:
            return

        size = clamp(height * 0.068 * self.lyric_scale, 24.0, 78.0)
        qf = self.font.qfont(size, QFont.Weight.Bold)
        fm = QFontMetricsF(qf)
        max_w = width * 0.82
        line_h = fm.height() * 1.28
        rows = _wrap_words(line.words, fm, max_w)
        total_h = len(rows) * line_h
        top_y = height * 0.44 - total_h / 2.0

        space_w = fm.horizontalAdvance(" ")
        pulse = 0.88 + 0.12 * math.sin(self.clock * 3.0)
        row_y = top_y
        painter.setFont(qf)

        for row in rows:
            row_w = sum(fm.horizontalAdvance(w.text) for w in row) + space_w * max(0, len(row) - 1)
            x = (width - row_w) / 2.0
            for w in row:
                ww = fm.horizontalAdvance(w.text)
                active = w.start <= self.song_time < w.end + 0.18
                sung = self.song_time >= w.start

                if active:
                    # Soft radial bloom behind active word
                    r = max(ww, line_h) * 0.75 * pulse
                    grad = QRadialGradient(QPointF(x + ww / 2.0, row_y + line_h / 2.0), r)
                    grad.setColorAt(0.0, with_alpha(self.colors.highlight, 0.35))
                    grad.setColorAt(1.0, with_alpha(self.colors.highlight, 0.0))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(grad)
                    painter.drawEllipse(QPointF(x + ww / 2.0, row_y + line_h / 2.0), r, r * 0.55)

                    # Multi-pass neon outline glow
                    for dx, dy, a in ((-2, 0, 0.35), (2, 0, 0.35), (0, -2, 0.35), (0, 2, 0.35)):
                        painter.setPen(with_alpha(self.colors.highlight, a))
                        painter.drawText(QRectF(x + dx, row_y + dy, ww + 6, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, w.text)
                    painter.setPen(QColor(255, 255, 255, 255))
                elif sung:
                    painter.setPen(with_alpha(self.colors.highlight, 0.85))
                else:
                    painter.setPen(with_alpha(self.colors.secondary, 0.32))

                painter.drawText(QRectF(x, row_y, ww + 6, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, w.text)
                x += ww + space_w
            row_y += line_h


class WavePainter:
    """Words float along a smooth horizontal sine wave; the active word crests and glows."""

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        clock: float,
        colors: LyricColors,
        font: LyricFont,
        lyric_scale: float,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.clock = clock
        self.colors = colors
        self.font = font
        self.lyric_scale = lyric_scale

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        if not self.lines:
            return
        cur = _current_line_index(self.lines, self.song_time)
        if cur < 0:
            return
        line = self.lines[cur]
        if not line.words:
            return

        size = clamp(height * 0.056 * self.lyric_scale, 20.0, 64.0)
        qf = self.font.qfont(size, QFont.Weight.DemiBold)
        fm = QFontMetricsF(qf)
        max_w = width * 0.84
        line_h = fm.height() * 1.4
        rows = _wrap_words(line.words, fm, max_w)
        total_h = len(rows) * line_h
        top_y = height / 2.0 - total_h / 2.0

        space_w = fm.horizontalAdvance(" ")
        row_y = top_y
        word_idx = 0
        for row in rows:
            row_w = sum(fm.horizontalAdvance(w.text) for w in row) + space_w * max(0, len(row) - 1)
            x = (width - row_w) / 2.0
            for w in row:
                ww = fm.horizontalAdvance(w.text)
                active = w.start <= self.song_time < w.end + 0.18
                sung = self.song_time >= w.start
                age = max(0.0, self.song_time - w.start)

                wave_y = math.sin(self.clock * 2.2 + word_idx * 0.7) * (height * 0.018)
                crest = -14.0 * math.exp(-age / 0.35) if active else 0.0
                scale = (1.16 + 0.06 * landing_kick(age)) if active else 1.0

                painter.save()
                painter.translate(x + ww / 2.0, row_y + line_h / 2.0 + wave_y + crest)
                painter.scale(scale, scale)
                painter.setFont(qf)
                if active:
                    painter.setPen(self.colors.highlight)
                elif sung:
                    painter.setPen(self.colors.text)
                else:
                    painter.setPen(with_alpha(self.colors.secondary, 0.38))
                painter.drawText(QRectF(-ww / 2.0 - 4, -line_h / 2.0, ww + 8, line_h), Qt.AlignmentFlag.AlignCenter, w.text)
                painter.restore()

                x += ww + space_w
                word_idx += 1
            row_y += line_h


class TypewriterPainter:
    """Clean, readable typewriter style with 3 fading previous lines and a blinking cursor."""

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        clock: float,
        colors: LyricColors,
        font: LyricFont,
        lyric_scale: float,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.clock = clock
        self.colors = colors
        self.font = font
        self.lyric_scale = lyric_scale

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        if not self.lines:
            return
        cur = _current_line_index(self.lines, self.song_time)
        if cur < 0:
            return

        size = clamp(height * 0.046 * self.lyric_scale, 18.0, 52.0)
        qf = monospace_font(size, QFont.Weight.Medium)
        fm = QFontMetricsF(qf)
        line_h = fm.height() * 1.65
        margin_x = max(48.0, width * 0.14)
        max_w = width - margin_x * 2.0
        cur_y = height * 0.56

        painter.setFont(qf)

        # Up to 3 previous lines fading upward
        for back in range(1, 4):
            idx = cur - back
            if idx < 0:
                break
            prev_text = " ".join(w.text for w in self.lines[idx].words)
            alpha = max(0.12, 0.52 - back * 0.14)
            painter.setPen(with_alpha(self.colors.secondary, alpha))
            painter.drawText(
                QRectF(margin_x, cur_y - back * line_h, max_w, line_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                prev_text,
            )

        # Current line typed character-by-character across each word's duration
        line = self.lines[cur]
        typed_parts: list[str] = []
        typing = False
        for idx, w in enumerate(line.words):
            if self.song_time < w.start:
                break
            dur = max(w.end - w.start, 0.06)
            frac = clamp((self.song_time - w.start) / min(dur, 0.5))
            n_chars = max(1, int(math.ceil(frac * len(w.text))))
            if idx > 0:
                typed_parts.append(" ")
            typed_parts.append(w.text[:n_chars])
            if frac < 1.0:
                typing = True
                break

        typed = "".join(typed_parts)
        painter.setPen(self.colors.text)
        painter.drawText(
            QRectF(margin_x, cur_y, max_w, line_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            typed,
        )

        # Blinking cursor
        blink = typing or (math.sin(2.0 * math.pi * self.clock * 1.2) > 0.0)
        if blink:
            cx = margin_x + fm.horizontalAdvance(typed) + 4.0
            cy = cur_y + (line_h - size * 1.05) / 2.0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.colors.highlight)
            painter.drawRoundedRect(QRectF(cx, cy, max(3.0, size * 0.12), size * 1.05), 1.5, 1.5)
