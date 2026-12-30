"""Constellation style: seeded star paths, no-crossing links, star-chart labels."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen

from ..geometry import clamp, seeded, segment_hits_rect, segments_cross, smoothstep, star_path
from ..lyrics import LyricLine, Word
from ..theme import LyricColors, LyricFont, with_alpha


class LabelSide(Enum):
    BELOW = "below"
    ABOVE = "above"
    RIGHT = "right"
    LEFT = "left"


@dataclass
class PlacedWord:
    word: Word
    center: QPointF
    label: QRectF
    side: LabelSide


@dataclass
class LayoutCache:
    key: str = ""
    lines: dict[int, list[PlacedWord]] = field(default_factory=dict)


@dataclass
class _Obstacles:
    stars: list[QPointF] = field(default_factory=list)
    labels: list[QRectF] = field(default_factory=list)
    links: list[tuple[QPointF, QPointF]] = field(default_factory=list)


def _measure_text(text: str, font: LyricFont, size: float) -> QSizeF:
    fm = QFontMetricsF(font.qfont(size))
    rect = fm.tightBoundingRect(text)
    w = max(fm.horizontalAdvance(text), rect.width())
    h = fm.height()
    return QSizeF(w, h)


class ConstellationPainter:
    """Faithful port of Lilt's ConstellationPainter."""

    minimum_word_length = 0.08
    reveal_minimum = 0.45
    kick_amount = 0.10
    active_tail = 0.20
    fade_seconds = 1.20
    active_scale = 1.50
    long_scale = 1.20
    star_clearance = 34.0

    def __init__(
        self,
        lines: list[LyricLine],
        song_time: float,
        clock: float,
        colors: LyricColors,
        font: LyricFont,
        lyric_scale: float,
        layouts: LayoutCache,
    ) -> None:
        self.lines = lines
        self.song_time = song_time
        self.clock = clock
        self.text_color = colors.text
        self.highlight = colors.highlight
        self.secondary = colors.secondary
        self.font = font
        self.lyric_scale = lyric_scale
        self.layouts = layouts

    def draw(self, painter: QPainter, width: float, height: float) -> None:
        size = QSizeF(width, height)
        self._draw_dust(painter, size)

        current = self._current_line_index()
        if current is None:
            return

        if current > 0:
            since = self.song_time - self.lines[current].start
            self._draw_line(current - 1, painter, size, fade=1.0 - clamp(since / self.fade_seconds))

        after_end = self.song_time - (self.lines[current].end + 3.0)
        self._draw_line(current, painter, size, fade=1.0 - clamp(after_end / 1.5))

    def _current_line_index(self) -> int | None:
        found: int | None = None
        for idx, line in enumerate(self.lines):
            if line.start <= self.song_time + 0.05:
                found = idx
        return found

    def _draw_dust(self, painter: QPainter, size: QSizeF) -> None:
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(26):
            x = seeded(500 + i, 1) * size.width()
            y = seeded(500 + i, 2) * size.height()
            radius = 1.0 + 1.2 * seeded(500 + i, 3)
            alpha = (0.6 + 0.4 * math.sin(0.8 * self.clock + seeded(500 + i, 4) * 6.28)) * 0.14
            painter.setBrush(with_alpha(self.text_color, alpha))
            painter.drawEllipse(QPointF(x, y), radius, radius)
        painter.restore()

    def _length(self, word: Word) -> float:
        return max(word.end - word.start, self.minimum_word_length)

    def _reveal(self, word: Word) -> float:
        linear = clamp((self.song_time - word.start) / max(self._length(word), self.reveal_minimum))
        return 1.0 - (1.0 - linear) ** 3

    def _kick(self, word: Word) -> float:
        t = self.song_time - word.start
        if t < 0.0:
            return 0.0
        return math.exp(-t / 0.3) * math.cos(8.0 * t + math.pi)

    def _is_current(self, word: Word) -> bool:
        return self.song_time >= word.start and self.song_time < word.end + self.active_tail

    def _is_long(self, word: Word, line: LyricLine) -> bool:
        if len(line.words) <= 1:
            return False
        avg = sum(self._length(w) for w in line.words) / len(line.words)
        return self._length(word) >= 1.6 * avg

    def _base_font_size(self, size: QSizeF) -> float:
        return size.width() * 0.72 * 0.026 * self.lyric_scale

    def _placed_words(self, index: int, size: QSizeF) -> list[PlacedWord]:
        first = self.lines[0].start if self.lines else 0.0
        last = self.lines[-1].end if self.lines else 0.0
        key = f"{len(self.lines)}|{first:.3f}|{last:.3f}|{int(size.width())}x{int(size.height())}|{self.font.value}|{self.lyric_scale:.2f}"
        if self.layouts.key != key:
            self.layouts.key = key
            self.layouts.lines = {}

        nxt = 0
        while nxt in self.layouts.lines and nxt < index:
            nxt += 1
        while nxt <= index:
            if nxt not in self.layouts.lines:
                before = self.layouts.lines.get(nxt - 1, []) if nxt > 0 else []
                self.layouts.lines[nxt] = self._layout(nxt, before, size)
            nxt += 1
        return self.layouts.lines.get(index, [])

    def _layout(self, index: int, previous: list[PlacedWord], size: QSizeF) -> list[PlacedWord]:
        line = self.lines[index]
        words = line.words
        if not words:
            return []

        base = self._base_font_size(size)
        text_sizes = [
            _measure_text(
                w.text.lower(),
                self.font,
                base * self.active_scale * (self.long_scale if self._is_long(w, line) else 1.0),
            )
            for w in words
        ]
        margin = QRectF(0, 0, size.width(), size.height()).adjusted(
            size.width() * 0.12,
            size.height() * 0.12,
            -size.width() * 0.12,
            -size.height() * 0.12,
        )

        obstacles = _Obstacles()
        for k, item in enumerate(previous):
            obstacles.stars.append(item.center)
            obstacles.labels.append(item.label)
            if k > 0:
                obstacles.links.append((previous[k - 1].center, item.center))

        steps = [0.0]
        for k in range(1, len(words)):
            s = max((text_sizes[k - 1].width() + text_sizes[k].width()) * 0.35, base * 3.0)
            s += base * 2.0 * seeded(index * 100 + k, 1)
            steps.append(s)

        planned = self._planned_headings(index, len(words))
        traced = [QPointF(0.0, 0.0)]
        for k in range(1, len(words)):
            prev_pt = traced[k - 1]
            traced.append(
                QPointF(
                    prev_pt.x() + math.cos(planned[k]) * steps[k],
                    prev_pt.y() + math.sin(planned[k]) * steps[k] * 0.8,
                )
            )
        xs = [p.x() for p in traced]
        ys = [p.y() for p in traced]
        traced_mid = QPointF((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)

        band = -0.14 if index % 2 == 0 else 0.14
        center = QPointF(
            size.width() / 2.0 - traced_mid.x(),
            size.height() * (0.5 + band) - traced_mid.y(),
        )

        start_hit: tuple[QPointF, QRectF, LabelSide] | None = None
        for attempt in range(40):
            if start_hit is not None:
                break
            wobble = 0.04 + 0.01 * attempt
            px = center.x() + (seeded(index, 20 + attempt) - 0.5) * 2.0 * wobble * size.width()
            py = center.y() + (seeded(index, 80 + attempt) - 0.5) * 2.0 * wobble * size.height()
            px = min(max(px, margin.left()), margin.right())
            py = min(max(py, margin.top()), margin.bottom())
            pt = QPointF(px, py)
            if not self._star_is_free(pt, obstacles):
                continue
            free = self._free_label(pt, text_sizes[0], self._gap(words[0], index), obstacles, size)
            if free is not None:
                start_hit = (pt, free[0], free[1])

        fallback = QPointF(margin.center().x(), margin.center().y())
        if start_hit is None:
            first_pt = fallback
            first_label = self._label_area(fallback, text_sizes[0], LabelSide.BELOW, 22.0)
            first_side = LabelSide.BELOW
        else:
            first_pt, first_label, first_side = start_hit

        placed = [PlacedWord(word=words[0], center=first_pt, label=first_label, side=first_side)]
        obstacles.stars.append(first_pt)
        obstacles.labels.append(first_label)

        prev_stars = len(previous)
        prev_labels = len(previous)
        prev_links = max(len(previous) - 1, 0)
        previous_cleared = False

        for k in range(1, len(words)):
            if not previous_cleared and words[k].start >= line.start + self.fade_seconds:
                del obstacles.stars[:prev_stars]
                del obstacles.labels[:prev_labels]
                del obstacles.links[:prev_links]
                previous_cleared = True

            frm = placed[k - 1].center
            step = steps[k]
            found: PlacedWord | None = None

            for attempt in range(160):
                if found is not None:
                    break
                ring = attempt // 16
                spread = 0.9 + (attempt % 16) * 0.35
                angle = planned[k] + (seeded(index * 100 + k, 10 + attempt) - 0.5) * spread
                dist = step * (1.0 + 0.25 * ring)
                pt = QPointF(frm.x() + math.cos(angle) * dist, frm.y() + math.sin(angle) * dist * 0.8)

                others = _Obstacles(
                    stars=list(obstacles.stars),
                    labels=list(obstacles.labels[:-1]),
                    links=list(obstacles.links),
                )
                if not (margin.contains(pt) and self._star_is_free(pt, others) and self._link_is_free(frm, pt, others)):
                    continue
                others.links.append((frm, pt))
                others.stars.append(pt)
                prev_free = self._free_label(frm, text_sizes[k - 1], self._gap(words[k - 1], index), others, size)
                if prev_free is None:
                    continue
                others.labels.append(prev_free[0])
                cur_free = self._free_label(pt, text_sizes[k], self._gap(words[k], index), others, size)
                if cur_free is None:
                    continue

                placed[k - 1].label = prev_free[0]
                placed[k - 1].side = prev_free[1]
                obstacles.labels[-1] = prev_free[0]
                found = PlacedWord(word=words[k], center=pt, label=cur_free[0], side=cur_free[1])

            if found is None:
                nearest = float("inf")
                for attempt in range(80):
                    pt = QPointF(
                        margin.left() + margin.width() * seeded(index * 100 + k, 200 + attempt),
                        margin.top() + margin.height() * seeded(index * 100 + k, 300 + attempt),
                    )
                    dist = math.hypot(pt.x() - frm.x(), pt.y() - frm.y())
                    if dist >= nearest or not self._star_is_free(pt, obstacles):
                        continue
                    cur_free = self._free_label(pt, text_sizes[k], self._gap(words[k], index), obstacles, size)
                    if cur_free is not None:
                        found = PlacedWord(word=words[k], center=pt, label=cur_free[0], side=cur_free[1])
                        nearest = dist

            if found is None:
                item = PlacedWord(
                    word=words[k],
                    center=frm,
                    label=self._label_area(frm, text_sizes[k], LabelSide.BELOW, 22.0),
                    side=LabelSide.BELOW,
                )
            else:
                item = found

            obstacles.links.append((frm, item.center))
            obstacles.stars.append(item.center)
            obstacles.labels.append(item.label)
            placed.append(item)

        return placed

    def _planned_headings(self, index: int, count: int) -> list[float]:
        base = (math.pi if seeded(index, 3) < 0.5 else 0.0) + (seeded(index, 5) - 0.5) * 0.6
        bend_sign = -1.0 if seeded(index, 6) < 0.5 else 1.0
        steps = float(max(count - 1, 1))
        shape_kind = int(seeded(index, 7) * 4)
        headings = [base]
        for k in range(1, max(count, 1)):
            step = float(k)
            if shape_kind == 0:
                turn = bend_sign * min(0.5, 2.4 / steps)
                heading = base - turn * steps / 2.0 + turn * step
            elif shape_kind == 1:
                heading = base + 0.85 * math.sin(step * 1.1 + seeded(index, 8) * 6.28)
            elif shape_kind == 2:
                heading = base + bend_sign * (0.7 if k % 2 == 0 else -0.7)
            else:
                half = steps / 2.0
                heading = base if step <= half else base + bend_sign * 0.6 * (step - half)
            headings.append(heading)
        return headings

    def _gap(self, word: Word, index: int) -> float:
        return 32.0 if self._is_long(word, self.lines[index]) else 22.0

    def _star_is_free(self, point: QPointF, obstacles: _Obstacles) -> bool:
        for s in obstacles.stars:
            if math.hypot(s.x() - point.x(), s.y() - point.y()) < 72.0:
                return False
        sc = self.star_clearance
        for lbl in obstacles.labels:
            if lbl.adjusted(-sc, -sc, sc, sc).contains(point):
                return False
        return True

    def _link_is_free(self, frm: QPointF, to: QPointF, obstacles: _Obstacles) -> bool:
        for a, b in obstacles.links:
            if a == frm or b == frm:
                continue
            if segments_cross(frm, to, a, b):
                return False
        for lbl in obstacles.labels:
            if segment_hits_rect(frm, to, lbl.adjusted(-4, -4, 4, 4)):
                return False
        for star in obstacles.stars:
            if star != frm and segment_hits_rect(frm, to, QRectF(star.x() - 12, star.y() - 12, 24, 24)):
                return False
        return True

    def _free_label(
        self,
        star: QPointF,
        text: QSizeF,
        gap: float,
        obstacles: _Obstacles,
        size: QSizeF,
    ) -> tuple[QRectF, LabelSide] | None:
        screen = QRectF(8, 8, size.width() - 16, size.height() - 16)
        sc = self.star_clearance
        for side in LabelSide:
            rect = self._label_area(star, text, side, gap)
            padded = rect.adjusted(-8, -4, 8, 4)
            if not screen.contains(rect):
                continue
            if any(segment_hits_rect(a, b, padded) for a, b in obstacles.links):
                continue
            if any(lbl.intersects(padded) for lbl in obstacles.labels):
                continue
            if any(s != star and rect.adjusted(-sc, -sc, sc, sc).contains(s) for s in obstacles.stars):
                continue
            return (rect, side)
        return None

    @staticmethod
    def _label_area(star: QPointF, text: QSizeF, side: LabelSide, gap: float) -> QRectF:
        w, h = text.width(), text.height()
        if side == LabelSide.BELOW:
            return QRectF(star.x() - w / 2.0, star.y() + gap, w, h)
        if side == LabelSide.ABOVE:
            return QRectF(star.x() - w / 2.0, star.y() - gap - h, w, h)
        if side == LabelSide.RIGHT:
            return QRectF(star.x() + gap, star.y() - h / 2.0, w, h)
        return QRectF(star.x() - gap - w, star.y() - h / 2.0, w, h)

    def _draw_line(self, index: int, painter: QPainter, size: QSizeF, fade: float) -> None:
        if fade <= 0.0:
            return
        painter.save()
        painter.setOpacity(fade)
        painter.translate(0.0, -(1.0 - fade) * 50.0)

        line = self.lines[index]
        base_font = self._base_font_size(size)
        placed = self._placed_words(index, size)

        # Links between consecutive stars
        for k in range(1, len(placed)):
            progress = self._reveal(placed[k].word)
            if progress <= 0.01:
                continue
            frm = placed[k - 1].center
            to = placed[k].center
            tip = QPointF(frm.x() + (to.x() - frm.x()) * progress, frm.y() + (to.y() - frm.y()) * progress)
            pen = QPen(with_alpha(self.highlight, 0.5 * progress), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(frm, tip)

        for item in placed:
            progress = self._reveal(item.word)
            if progress <= 0.0:
                continue
            current = self._is_current(item.word)
            is_long = self._is_long(item.word, line)
            spring = self._kick(item.word)
            age = self.song_time - item.word.start

            twinkle = 1.0 + 0.08 * math.sin(
                2.0 * math.pi * 1.4 * self.clock + seeded(int(item.word.start * 1000), 7) * 6.28
            )
            radius = progress * (1.0 + self.kick_amount * spring) * (13.5 if current else 9.0) * twinkle
            if is_long:
                radius *= 1.4

            # Star
            painter.save()
            painter.setOpacity(fade * (1.0 if current else 0.55))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.highlight if current else self.text_color)
            painter.drawPath(star_path(item.center, radius))
            painter.restore()

            # Pulsing ring for current word
            if current:
                phase = (max(age, 0.0) * 1.2) % 1.0
                ring_r = (1.0 + 4.0 * phase) * radius / 2.0
                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(with_alpha(self.highlight, (1.0 - phase) * 0.8), 2.0))
                painter.drawEllipse(item.center, ring_r, ring_r)
                painter.restore()

            # Word label
            font_size = base_font * (self.active_scale if current else 1.0)
            if is_long:
                font_size *= self.long_scale
            color = self.text_color if current else self.secondary
            text = item.word.text.lower()
            qf = self.font.qfont(font_size)
            fm = QFontMetricsF(qf)
            tw = fm.horizontalAdvance(text)
            th = fm.height()

            fade_in = smoothstep(age / 0.5)
            scale = 1.0 + 0.06 * math.exp(-max(age, 0.0) / 0.3)
            settle = (1.0 - fade_in) * 10.0

            rect = item.label
            if item.side == LabelSide.BELOW:
                pin = QPointF(rect.center().x(), rect.top())
                draw_rect = QRectF(-tw / 2.0, 0.0, tw, th)
            elif item.side == LabelSide.ABOVE:
                pin = QPointF(rect.center().x(), rect.bottom())
                draw_rect = QRectF(-tw / 2.0, -th, tw, th)
            elif item.side == LabelSide.RIGHT:
                pin = QPointF(rect.left(), rect.center().y())
                draw_rect = QRectF(0.0, -th / 2.0, tw, th)
            else:
                pin = QPointF(rect.right(), rect.center().y())
                draw_rect = QRectF(-tw, -th / 2.0, tw, th)

            painter.save()
            painter.setOpacity(fade * fade_in * (1.0 if current else 0.55))
            painter.translate(pin.x(), pin.y() + settle)
            painter.rotate(3.0 * spring)
            painter.scale(scale, scale)
            painter.setFont(qf)
            # Subtle drop shadow
            painter.setPen(QColor(0, 0, 0, 140))
            painter.drawText(draw_rect.translated(0, 2), Qt.AlignmentFlag.AlignCenter, text)
            painter.setPen(color)
            painter.drawText(draw_rect, Qt.AlignmentFlag.AlignCenter, text)
            painter.restore()

        painter.restore()
