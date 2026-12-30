"""Ship and Visual styles: 3D-tilting wall of the last 5 sung words with optional icons."""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QTransform

from ..geometry import clamp, seeded, stable_seed
from ..lyrics import LyricLine, Word
from ..theme import LyricColors, LyricFont, readable_on
from ..word_icons import SHARED_WORD_ICONS, draw_vector_icon


@dataclass
class _WallItem:
    word: Word
    id: str
    average_length: float


class WallPainter:
    """Renders Ship (sway=1.0, with_icons=False) and Visual (sway=0.5, with_icons=True)."""

    visible_words = 5
    line_hold = 0.8

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        clock: float,
        colors: LyricColors,
        font: LyricFont,
        lyric_scale: float,
        sway: float = 1.0,
        with_icons: bool = False,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.clock = clock
        self.colors = colors
        self.font = font
        self.lyric_scale = lyric_scale
        self.sway = sway
        self.with_icons = with_icons

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        items = self._started_words()
        if not items:
            return

        wall_height = height * 0.56
        spacing = -0.012 * wall_height
        indent_max = width * 0.07

        # Measure each row so we can center the vertical stack inside the 3D wall frame
        rows = []
        total_h = 0.0
        max_row_w = 0.0
        for idx, item in enumerate(items):
            fsize = self._font_size(item, wall_height, width)
            qf = self.font.qfont(fsize)
            fm = QFontMetricsF(qf)
            text = item.word.text.lower()
            seed = stable_seed(item.id)
            banded = seeded(seed, 3) < 0.2
            pad_x = fsize * 0.14 if banded else 0.0
            pad_y = fsize * 0.02 if banded else 0.0
            tw = fm.horizontalAdvance(text) + 2.0 * pad_x
            th = fm.height() + 2.0 * pad_y
            symbol = SHARED_WORD_ICONS.symbol(item.word.text) if self.with_icons else None
            icon_first = seeded(seed, 4) < 0.5
            icon_sz = fsize * 0.8 if symbol else 0.0
            icon_gap = fsize * 0.18 if symbol else 0.0
            indent = indent_max * seeded(seed, 2)
            row_w = indent + tw + (icon_sz + icon_gap if symbol else 0.0)
            max_row_w = max(max_row_w, row_w)
            rows.append((item, idx, fsize, qf, text, seed, banded, pad_x, pad_y, tw, th, symbol, icon_first, icon_sz, icon_gap, indent))
            total_h += th + (spacing if idx > 0 else 0.0)

        # Apply 3D yaw/pitch/breathing transform around center of canvas
        yaw = math.sin(0.35 * self.clock) * 16.0 * self.sway
        pitch = math.sin(0.22 * self.clock) * 7.0 * self.sway
        breath = 1.0 + math.sin(0.17 * self.clock) * 0.035 * self.sway

        painter.save()
        xform = QTransform()
        xform.translate(width / 2.0, height / 2.0)
        xform.rotate(yaw, Qt.Axis.YAxis)
        xform.rotate(pitch, Qt.Axis.XAxis)
        xform.scale(breath, breath)
        painter.setTransform(xform, combine=True)

        y = -total_h / 2.0
        left_x = -max_row_w / 2.0

        for (item, idx, fsize, qf, text, seed, banded, pad_x, pad_y, tw, th, symbol, icon_first, icon_sz, icon_gap, indent) in rows:
            newest = idx == len(items) - 1
            age = max(0.0, self.song_time - item.word.start)
            # Spring pop-in over ~0.25 s
            pop_scale = 1.0 - math.exp(-age / 0.08) * math.cos(14.0 * age) * 0.25 if age < 0.5 else 1.0
            pop_alpha = clamp(age / 0.12)
            tilt = (seeded(seed, 1) * 2.0 - 1.0) * 4.5

            row_center_y = y + th / 2.0
            row_x = left_x + indent

            painter.save()
            painter.setOpacity(pop_alpha * (1.0 if newest else 0.7))
            painter.translate(row_x + tw / 2.0, row_center_y)
            painter.rotate(tilt)
            painter.scale(pop_scale, pop_scale)
            painter.translate(-tw / 2.0, -th / 2.0)

            cur_x = 0.0
            if symbol and icon_first:
                self._draw_icon(painter, symbol, QPointF(cur_x + icon_sz / 2.0, th / 2.0), icon_sz, age)
                cur_x += icon_sz + icon_gap

            box = QRectF(cur_x, 0.0, tw, th)
            if banded:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(self.colors.highlight)
                painter.drawRect(box)

            fg = readable_on(self.colors.highlight) if banded else (self.colors.text if newest else self.colors.secondary)
            painter.setFont(qf)
            if not banded:
                painter.setPen(QColor(0, 0, 0, 140))
                painter.drawText(box.translated(0, 2), Qt.AlignmentFlag.AlignCenter, text)
            painter.setPen(fg)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
            cur_x += tw

            if symbol and not icon_first:
                cur_x += icon_gap
                self._draw_icon(painter, symbol, QPointF(cur_x + icon_sz / 2.0, th / 2.0), icon_sz, age)

            painter.restore()
            y += th + spacing

        painter.restore()

    def _draw_icon(self, painter: QPainter, symbol: str, center: QPointF, size: float, age: float) -> None:
        spring = 1.0 - math.exp(-age / 0.09) * math.cos(14.0 * age) * 0.45
        angle = -14.0 * math.exp(-age / 0.14)
        painter.save()
        painter.translate(center)
        painter.rotate(angle)
        painter.scale(max(0.1, spring), max(0.1, spring))
        draw_vector_icon(painter, symbol, QPointF(0, 0), size, self.colors.highlight)
        painter.restore()

    def _started_words(self) -> list[_WallItem]:
        t = self.song_time
        current: int | None = None
        for idx, line in enumerate(self.lines):
            start = line.words[0].start if line.words else line.start
            if start <= t:
                current = idx
        if current is None:
            return []
        line = self.lines[current]
        if not line.words or t > line.words[-1].end + self.line_hold:
            return []
        avg = sum(max(w.end - w.start, 0.01) for w in line.words) / len(line.words)
        items = [
            _WallItem(word=w, id=f"{current}-{k}", average_length=avg)
            for k, w in enumerate(line.words)
            if w.start <= t
        ]
        return items[-self.visible_words :]

    def _font_size(self, item: _WallItem, wall_height: float, width: float) -> float:
        length = max(item.word.end - item.word.start, 0.01)
        ratio = clamp(math.sqrt(length / item.average_length), 0.75, 1.55)
        size = wall_height * 0.075 * ratio / 0.7 * self.lyric_scale
        fm = QFontMetricsF(self.font.qfont(size))
        measured = fm.horizontalAdvance(item.word.text.lower())
        if measured > width * 0.62 and measured > 0:
            size *= (width * 0.62) / measured
        return size
