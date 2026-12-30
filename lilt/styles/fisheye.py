"""Fisheye and Fisheye Visual styles: previous, current, and next word under a convex lens."""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter

from ..geometry import clamp, seeded, stable_seed
from ..lyrics import LyricLine, Word
from ..theme import LyricColors, LyricFont
from ..word_icons import SHARED_WORD_ICONS, draw_vector_icon


@dataclass
class _Row:
    word: Word
    id: str
    role: int  # -1 previous, 0 current, 1 next


class FisheyePainter:
    """Applies the convex lens curve k = 1 + 0.45 * r^2.2 per row."""

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        colors: LyricColors,
        font: LyricFont,
        lyric_scale: float,
        with_icons: bool = False,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.colors = colors
        self.font = font
        self.lyric_scale = lyric_scale
        self.with_icons = with_icons

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        rows = self._visible_rows()
        if not rows:
            return

        lens_height = height * 0.56
        cx = width / 2.0
        cy = height / 2.0

        for row in rows:
            scale = 1.0 if row.role == 0 else 0.58
            opacity = 1.0 if row.role == 0 else 0.68
            fsize = lens_height * 0.42 * 0.42 * scale * self.lyric_scale
            text = row.word.text.lower()
            qf = self.font.qfont(fsize)
            fm = QFontMetricsF(qf)
            measured = fm.horizontalAdvance(text)
            if measured > width * 0.8 and measured > 0:
                fsize *= (width * 0.8) / measured
                qf = self.font.qfont(fsize)
                fm = QFontMetricsF(qf)
                measured = fm.horizontalAdvance(text)

            offset = float(row.role) * lens_height * 0.36
            r = abs(offset) / (lens_height / 2.0)
            k = 1.0 + 0.45 * (r ** 2.2)

            symbol = SHARED_WORD_ICONS.symbol(row.word.text) if self.with_icons else None
            icon_first = seeded(stable_seed(row.id), 4) < 0.5
            icon_sz = fsize * 0.8 if symbol else 0.0
            icon_gap = fsize * 0.18 if symbol else 0.0
            total_w = measured + (icon_sz + icon_gap if symbol else 0.0)
            th = fm.height()

            # Subtle spring pop when the current word arrives
            age = max(0.0, self.song_time - row.word.start) if row.role == 0 else 1.0
            pop = 1.0 + 0.08 * math.exp(-age / 0.1) * math.cos(14.0 * age) if row.role == 0 else 1.0

            painter.save()
            painter.setOpacity(opacity)
            painter.translate(cx, cy + offset / k)
            painter.scale((1.0 / k) * pop, (1.0 / (k * k)) * pop)

            x = -total_w / 2.0
            if symbol and icon_first:
                draw_vector_icon(painter, symbol, QPointF(x + icon_sz / 2.0, 0.0), icon_sz, self.colors.highlight)
                x += icon_sz + icon_gap

            text_rect = QRectF(x, -th / 2.0, measured, th)
            painter.setFont(qf)
            painter.setPen(QColor(0, 0, 0, 140))
            painter.drawText(text_rect.translated(0, 2), Qt.AlignmentFlag.AlignCenter, text)
            painter.setPen(self.colors.text if row.role == 0 else self.colors.secondary)
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, text)
            x += measured

            if symbol and not icon_first:
                x += icon_gap
                draw_vector_icon(painter, symbol, QPointF(x + icon_sz / 2.0, 0.0), icon_sz, self.colors.highlight)

            painter.restore()

    def _visible_rows(self) -> list[_Row]:
        line_index: int | None = None
        for idx, line in enumerate(self.lines):
            start = line.words[0].start if line.words else line.start
            if start <= self.song_time:
                line_index = idx
        if line_index is None:
            return []
        words = self.lines[line_index].words
        if not words or self.song_time > words[-1].end + 0.8:
            return []
        current = 0
        for k, w in enumerate(words):
            if w.start <= self.song_time:
                current = k
        rows: list[_Row] = []
        for offset in (-1, 0, 1):
            k = current + offset
            if 0 <= k < len(words):
                rows.append(_Row(word=words[k], id=f"{line_index}-{k}", role=offset))
        return rows
