"""Clean, everyday lyric styles: Apple Music, Spotify, Minimal, Karaoke, and Cinema."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QRadialGradient,
)

from ..geometry import clamp, smoothstep
from ..lyrics import LyricLine, Word
from ..theme import LyricColors, LyricFont, with_alpha


def _current_line_index(lines: list[LyricLine], song_time: float) -> int:
    """Returns the active line index (or 0 before the first line starts)."""
    if not lines:
        return -1
    found = 0
    for idx, line in enumerate(lines):
        start = line.words[0].start if line.words else line.start
        if start <= song_time + 0.05:
            found = idx
    return found


def _wrap_words(words: list[Word], fm: QFontMetricsF, max_width: float) -> list[list[Word]]:
    """Wraps a LyricLine's words into visual rows that fit within `max_width`."""
    if not words:
        return []
    space_w = fm.horizontalAdvance(" ")
    rows: list[list[Word]] = []
    current: list[Word] = []
    cur_w = 0.0
    for w in words:
        ww = fm.horizontalAdvance(w.text)
        if current and cur_w + space_w + ww > max_width:
            rows.append(current)
            current = [w]
            cur_w = ww
        else:
            cur_w = (cur_w + space_w + ww) if current else ww
            current.append(w)
    if current:
        rows.append(current)
    return rows


def _smooth_scroll_index(lines: list[LyricLine], song_time: float, current: int) -> float:
    """Smoothly eases the scroll target from current-1 to current over 0.42s."""
    if current <= 0:
        return 0.0
    start = lines[current].words[0].start if lines[current].words else lines[current].start
    t = clamp((song_time - start) / 0.42)
    ease = 1.0 - (1.0 - t) ** 3
    return float(current - 1) + ease


class AppleMusicPainter:
    """Smooth left-aligned scrolling lyrics with word-by-word glow & lift, Apple Music style."""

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

        # Subtle ambient album-tinted radial wash in background
        bg_grad = QRadialGradient(width * 0.28, height * 0.45, max(width, height) * 0.75)
        bg_grad.setColorAt(0.0, with_alpha(self.colors.highlight, 0.16))
        bg_grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.fillRect(QRectF(0, 0, width, height), bg_grad)

        cur = _current_line_index(self.lines, self.song_time)
        if cur < 0:
            return

        scroll_idx = _smooth_scroll_index(self.lines, self.song_time, cur)
        margin_x = max(48.0, width * 0.12)
        max_w = width - margin_x * 2.0
        base_size = clamp(height * 0.056 * self.lyric_scale, 20.0, 68.0)

        qf_active = self.font.qfont(base_size, QFont.Weight.Bold)
        fm_active = QFontMetricsF(qf_active)
        line_h = fm_active.height() * 1.25
        block_gap = line_h * 0.85

        # Measure heights for nearby lines so scrolling aligns smoothly
        visible_range = range(max(0, cur - 4), min(len(self.lines), cur + 7))
        wrapped_map = {i: _wrap_words(self.lines[i].words, fm_active, max_w) for i in visible_range}
        heights = {i: max(1, len(wrapped_map[i])) * line_h + block_gap for i in visible_range}

        # Compute y offsets relative to scroll_idx anchored at 40% height
        anchor_y = height * 0.38
        base_idx = int(math.floor(scroll_idx))
        frac = scroll_idx - base_idx

        y_pos: dict[int, float] = {}
        y_pos[base_idx] = anchor_y - frac * heights.get(base_idx, line_h + block_gap)
        for i in range(base_idx + 1, min(len(self.lines), cur + 7)):
            y_pos[i] = y_pos[i - 1] + heights.get(i - 1, line_h + block_gap)
        for i in range(base_idx - 1, max(0, cur - 4) - 1, -1):
            y_pos[i] = y_pos[i + 1] - heights.get(i, line_h + block_gap)

        space_w = fm_active.horizontalAdvance(" ")

        for i in visible_range:
            y = y_pos.get(i)
            if y is None or y > height + 100 or y + heights[i] < -100:
                continue
            dist = abs(i - scroll_idx)
            is_active = i == cur
            alpha = 1.0 if is_active else max(0.14, 0.42 - dist * 0.08)
            scale = 1.0 if is_active else max(0.88, 0.96 - dist * 0.02)

            painter.save()
            painter.translate(margin_x, y)
            painter.scale(scale, scale)
            painter.setFont(qf_active)

            row_y = 0.0
            for row in wrapped_map[i]:
                x = 0.0
                for word in row:
                    ww = fm_active.horizontalAdvance(word.text)
                    if is_active:
                        dur = max(word.end - word.start, 0.08)
                        prog = clamp((self.song_time - word.start) / dur)
                        sung = self.song_time >= word.end
                        singing = word.start <= self.song_time < word.end + 0.12
                        lift = -3.5 * math.sin(prog * math.pi) if singing else 0.0

                        # Unsung dim text
                        painter.setPen(with_alpha(self.colors.text, 0.34))
                        painter.drawText(QRectF(x, row_y + lift, ww + 4, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, word.text)

                        # Sung / sweeping bright text
                        if prog > 0.0:
                            painter.save()
                            clip_w = ww + 4 if sung else (ww * prog)
                            painter.setClipRect(QRectF(x, row_y + lift - 8, clip_w, line_h + 16))
                            painter.setPen(self.colors.text if sung else self.colors.text)
                            painter.drawText(QRectF(x, row_y + lift, ww + 4, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, word.text)
                            painter.restore()
                    else:
                        painter.setPen(with_alpha(self.colors.text if i < cur else self.colors.secondary, alpha))
                        painter.drawText(QRectF(x, row_y, ww + 4, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, word.text)
                    x += ww + space_w
                row_y += line_h
            painter.restore()


class SpotifyPainter:
    """Spotify-inspired lyrics view: tinted dark backdrop, crisp scrolling lines, bright sung progress."""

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
        # Spotify-style rich tinted backdrop derived from highlight color
        grad = QLinearGradient(0, 0, 0, height)
        top_c = QColor(self.colors.highlight)
        top_c = top_c.darker(320)
        top_c.setAlpha(255)
        bot_c = QColor(self.colors.highlight)
        bot_c = bot_c.darker(600)
        bot_c.setAlpha(255)
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(1.0, bot_c)
        painter.fillRect(QRectF(0, 0, width, height), grad)

        if not self.lines:
            return
        cur = _current_line_index(self.lines, self.song_time)
        if cur < 0:
            return

        scroll_idx = _smooth_scroll_index(self.lines, self.song_time, cur)
        margin_x = max(54.0, width * 0.14)
        max_w = width - margin_x * 2.0
        base_size = clamp(height * 0.052 * self.lyric_scale, 20.0, 62.0)

        qf = self.font.qfont(base_size, QFont.Weight.Bold)
        fm = QFontMetricsF(qf)
        line_h = fm.height() * 1.24
        block_gap = line_h * 0.65

        visible_range = range(max(0, cur - 5), min(len(self.lines), cur + 8))
        wrapped = {i: _wrap_words(self.lines[i].words, fm, max_w) for i in visible_range}
        heights = {i: max(1, len(wrapped[i])) * line_h + block_gap for i in visible_range}

        anchor_y = height * 0.42
        base_idx = int(math.floor(scroll_idx))
        frac = scroll_idx - base_idx

        y_pos: dict[int, float] = {}
        y_pos[base_idx] = anchor_y - frac * heights.get(base_idx, line_h + block_gap)
        for i in range(base_idx + 1, min(len(self.lines), cur + 8)):
            y_pos[i] = y_pos[i - 1] + heights.get(i - 1, line_h + block_gap)
        for i in range(base_idx - 1, max(0, cur - 5) - 1, -1):
            y_pos[i] = y_pos[i + 1] - heights.get(i, line_h + block_gap)

        painter.setFont(qf)
        for i in visible_range:
            y = y_pos.get(i)
            if y is None or y > height + 80 or y + heights[i] < -80:
                continue
            if i == cur:
                col = QColor(255, 255, 255, 255)
            elif i < cur:
                col = QColor(255, 255, 255, 170)
            else:
                col = QColor(255, 255, 255, 72)

            painter.setPen(col)
            row_y = y
            for row in wrapped[i]:
                text = " ".join(w.text for w in row)
                painter.drawText(QRectF(margin_x, row_y, max_w, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
                row_y += line_h


class MinimalPainter:
    """Ultra-clean centered single-focus lyrics with subtle previous & next lines."""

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
        start = line.words[0].start if line.words else line.start
        age = max(0.0, self.song_time - start)
        enter = smoothstep(age / 0.35)
        dy = (1.0 - enter) * 14.0

        main_size = clamp(height * 0.062 * self.lyric_scale, 22.0, 72.0)
        sub_size = main_size * 0.56
        qf_main = self.font.qfont(main_size, QFont.Weight.DemiBold)
        qf_sub = self.font.qfont(sub_size, QFont.Weight.Normal)
        fm_main = QFontMetricsF(qf_main)
        max_w = width * 0.80
        line_h = fm_main.height() * 1.28

        rows = _wrap_words(line.words, fm_main, max_w)
        total_h = len(rows) * line_h
        top_y = height / 2.0 - total_h / 2.0 + dy

        # Previous line (faint)
        if cur > 0:
            prev_text = " ".join(w.text for w in self.lines[cur - 1].words)
            painter.setFont(qf_sub)
            painter.setPen(with_alpha(self.colors.secondary, 0.28))
            painter.drawText(
                QRectF(width * 0.1, top_y - line_h * 1.15, width * 0.8, line_h),
                Qt.AlignmentFlag.AlignCenter,
                prev_text,
            )

        # Current line with word-by-word highlight
        painter.setFont(qf_main)
        space_w = fm_main.horizontalAdvance(" ")
        row_y = top_y
        for row in rows:
            row_w = sum(fm_main.horizontalAdvance(w.text) for w in row) + space_w * max(0, len(row) - 1)
            x = (width - row_w) / 2.0
            for w in row:
                ww = fm_main.horizontalAdvance(w.text)
                if self.song_time >= w.start and self.song_time < w.end + 0.15:
                    col = self.colors.highlight
                elif self.song_time >= w.start:
                    col = self.colors.text
                else:
                    col = with_alpha(self.colors.secondary, 0.45)
                painter.setPen(with_alpha(col, enter))
                painter.drawText(QRectF(x, row_y, ww + 4, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, w.text)
                x += ww + space_w
            row_y += line_h

        # Next line (faint)
        if cur + 1 < len(self.lines):
            next_text = " ".join(w.text for w in self.lines[cur + 1].words)
            painter.setFont(qf_sub)
            painter.setPen(with_alpha(self.colors.secondary, 0.24))
            painter.drawText(
                QRectF(width * 0.1, top_y + total_h + line_h * 0.25, width * 0.8, line_h),
                Qt.AlignmentFlag.AlignCenter,
                next_text,
            )


class KaraokePainter:
    """Classic karaoke sweep: smooth horizontal fill across each word + next-line preview."""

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
        main_size = clamp(height * 0.068 * self.lyric_scale, 24.0, 78.0)
        qf = self.font.qfont(main_size, QFont.Weight.Bold)
        fm = QFontMetricsF(qf)
        max_w = width * 0.84
        line_h = fm.height() * 1.25
        rows = _wrap_words(line.words, fm, max_w)
        total_h = len(rows) * line_h
        top_y = height * 0.46 - total_h / 2.0

        painter.setFont(qf)
        space_w = fm.horizontalAdvance(" ")
        row_y = top_y
        for row in rows:
            row_w = sum(fm.horizontalAdvance(w.text) for w in row) + space_w * max(0, len(row) - 1)
            x = (width - row_w) / 2.0
            for w in row:
                ww = fm.horizontalAdvance(w.text)
                dur = max(w.end - w.start, 0.05)
                prog = clamp((self.song_time - w.start) / dur)

                # Base unsung word
                painter.setPen(with_alpha(self.colors.secondary, 0.42))
                painter.drawText(QRectF(x, row_y, ww + 4, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, w.text)

                # Karaoke highlight sweep
                if prog > 0.0:
                    painter.save()
                    painter.setClipRect(QRectF(x, row_y - 4, (ww + 4) * prog, line_h + 8))
                    painter.setPen(self.colors.highlight)
                    painter.drawText(QRectF(x, row_y, ww + 4, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, w.text)
                    painter.restore()
                x += ww + space_w
            row_y += line_h

        # Subtle phrase progress bar
        line_span = max(line.end - line.start, 0.1)
        bar_prog = clamp((self.song_time - line.start) / line_span)
        bar_w = min(width * 0.36, 360.0)
        bar_x = (width - bar_w) / 2.0
        bar_y = top_y + total_h + 22.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 36))
        painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, 3.0), 1.5, 1.5)
        painter.setBrush(self.colors.highlight)
        painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_w * bar_prog, 3.0), 1.5, 1.5)

        # Next line preview
        if cur + 1 < len(self.lines):
            next_text = " ".join(w.text for w in self.lines[cur + 1].words)
            qf_next = self.font.qfont(main_size * 0.52, QFont.Weight.Medium)
            painter.setFont(qf_next)
            painter.setPen(with_alpha(self.colors.secondary, 0.48))
            painter.drawText(
                QRectF(width * 0.1, bar_y + 24.0, width * 0.8, line_h),
                Qt.AlignmentFlag.AlignCenter,
                next_text,
            )


class CinemaPainter:
    """Lower-third cinematic subtitles with refined serif typography and soft fade."""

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
        start = line.words[0].start if line.words else line.start
        end = line.words[-1].end if line.words else line.end
        if self.song_time > end + 2.5:
            return

        fade_in = smoothstep((self.song_time - start) / 0.35)
        fade_out = 1.0 - smoothstep((self.song_time - (end + 1.2)) / 1.0)
        alpha = fade_in * fade_out

        # Subtle letterbox vignette at top & bottom
        bar_h = height * 0.08
        painter.fillRect(QRectF(0, 0, width, bar_h), QColor(12, 12, 16, 220))
        painter.fillRect(QRectF(0, height - bar_h, width, bar_h), QColor(12, 12, 16, 220))

        size = clamp(height * 0.044 * self.lyric_scale, 18.0, 52.0)
        qf = LyricFont.SERIF.qfont(size, QFont.Weight.Normal)
        qf.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 104.0)
        fm = QFontMetricsF(qf)
        max_w = width * 0.76
        line_h = fm.height() * 1.32
        rows = _wrap_words(line.words, fm, max_w)
        total_h = len(rows) * line_h
        top_y = height * 0.78 - total_h / 2.0

        painter.save()
        painter.setOpacity(alpha)
        painter.setFont(qf)
        space_w = fm.horizontalAdvance(" ")
        row_y = top_y
        for row in rows:
            row_w = sum(fm.horizontalAdvance(w.text) for w in row) + space_w * max(0, len(row) - 1)
            x = (width - row_w) / 2.0
            for w in row:
                ww = fm.horizontalAdvance(w.text)
                active = w.start <= self.song_time < w.end + 0.15
                col = self.colors.text if active or self.song_time >= w.start else with_alpha(self.colors.secondary, 0.55)
                # Soft drop shadow
                painter.setPen(QColor(0, 0, 0, 180))
                painter.drawText(QRectF(x, row_y + 2, ww + 6, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, w.text)
                painter.setPen(col)
                painter.drawText(QRectF(x, row_y, ww + 6, line_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, w.text)
                x += ww + space_w
            row_y += line_h
        painter.restore()
