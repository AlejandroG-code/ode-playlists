"""Branches and Web styles: growing wavy stem with word branches, and 12-spoke spider web."""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QRadialGradient

from ..geometry import clamp, landing_kick, partial_path, point_on, seeded, smoothstep
from ..lyrics import LyricLine, Word
from ..theme import LyricColors, LyricFont, monospace_font, with_alpha


@dataclass
class LineMoment:
    index: int
    line: LyricLine
    start: float
    end: float
    fade_out: float
    average_length: float


def current_moment(lines: list[LyricLine], t: float) -> LineMoment | None:
    found: int | None = None
    for idx, line in enumerate(lines):
        start = line.words[0].start if line.words else line.start
        if start <= t:
            found = idx
    if found is None or not lines[found].words:
        return None
    line = lines[found]
    first, last = line.words[0], line.words[-1]
    avg = sum(max(w.end - w.start, 0.08) for w in line.words) / len(line.words)
    return LineMoment(
        index=found,
        line=line,
        start=first.start,
        end=last.end,
        fade_out=smoothstep((t - last.end) / 0.8),
        average_length=avg,
    )


def _draw_label(
    painter: QPainter,
    text: str,
    point: QPointF,
    size: float,
    color: QColor,
    font: LyricFont,
    age: float,
    opacity: float,
) -> None:
    alpha = opacity * clamp(age / 0.1)
    if alpha <= 0.005:
        return
    qf = font.qfont(size)
    fm = QFontMetricsF(qf)
    low = text.lower()
    tw = fm.horizontalAdvance(low)
    th = fm.height()
    pop = 1.0 + 0.3 * math.exp(-max(age, 0.0) / 0.1)

    painter.save()
    painter.setOpacity(alpha)
    painter.translate(point)
    painter.rotate(8.0 * landing_kick(age))
    painter.scale(pop, pop)
    painter.setFont(qf)
    rect = QRectF(-tw / 2.0, -th / 2.0, tw, th)
    painter.setPen(QColor(0, 0, 0, 120))
    painter.drawText(rect.translated(0, 2), Qt.AlignmentFlag.AlignCenter, low)
    painter.setPen(color)
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, low)
    painter.restore()


@dataclass
class _BranchShape:
    side: float
    dx: float
    dy: float


class BranchesPainter:
    """Wavy stem growing across the screen; each word sprouts a curved branch with a node."""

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
        self._draw_glyphs(painter, width, height)
        moment = current_moment(self.lines, self.song_time)
        if moment is None:
            return

        span = max(0.1, moment.end - moment.start)
        stem = self._stem_points(moment, width, height)

        p = clamp((self.song_time - moment.start) / span)
        grown = 1.0 - (1.0 - p) ** 2

        stem_pen = QPen(
            with_alpha(self.colors.text, 0.85),
            2.0,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
        painter.setPen(stem_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(partial_path(stem, moment.fade_out * grown, grown))

        shapes = self._branch_shapes(moment, stem, width, height)
        for i, word in enumerate(moment.line.words):
            self._draw_branch(word, shapes[i], moment, stem, width, height, painter)

        # Glowing head & 3 trailing ghosts
        pulse = 1.0 + 0.2 * (0.5 + 0.5 * math.sin(3.4 * self.clock))
        head = point_on(stem, grown)
        if moment.fade_out == 0.0:
            painter.setPen(Qt.PenStyle.NoPen)
            for n in range(1, 4):
                lagged = 1.0 - (1.0 - clamp((self.song_time - 0.016 * n - moment.start) / span)) ** 2
                ghost = point_on(stem, lagged)
                rad = 4.05 / math.sqrt(n)
                painter.setBrush(with_alpha(self.colors.highlight, min(8.0 * grown, 1.0) * 0.5 / n))
                painter.drawEllipse(ghost, rad, rad)

            glow_r = 14.0 * pulse
            grad = QRadialGradient(head, glow_r)
            grad.setColorAt(0.0, with_alpha(self.colors.highlight, 0.7))
            grad.setColorAt(1.0, with_alpha(self.colors.highlight, 0.0))
            painter.setBrush(grad)
            painter.drawEllipse(head, glow_r, glow_r)

            painter.setBrush(with_alpha(self.colors.highlight, 0.9))
            painter.drawEllipse(head, 4.5 * pulse, 4.5 * pulse)
        else:
            f = moment.fade_out
            rad = (9.0 + 63.0 * (1.0 - (1.0 - f) ** 2)) / 2.0
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(with_alpha(self.colors.highlight, 1.0 - f), 2.5))
            painter.drawEllipse(head, rad, rad)

    def _stem_points(self, moment: LineMoment, width: float, height: float) -> list[QPointF]:
        seed = int(moment.start * 1000)
        phase = 2.0 * math.pi * seeded(seed, 1)
        wobble = 0.8 + 0.4 * seeded(seed, 2)
        left = width * 0.11
        pts: list[QPointF] = []
        for i in range(73):
            t = i / 72.0
            wave = (
                math.sin(phase + wobble * 2.6 * 2.0 * math.pi * t)
                + 0.45 * math.sin(1.9 * phase + 2.0 * math.pi * 2.35 * t - 1.84 * self.clock)
                + 0.2 * math.sin(1.84 * 1.35 * self.clock + 2.0 * math.pi * 3.65 * t)
            )
            y = height / 2.0 + height * 0.06 * math.sin(math.pi * t) * wave
            pts.append(QPointF(left + width * 0.78 * t, y))
        return pts

    def _branch_shapes(
        self, moment: LineMoment, stem: list[QPointF], width: float, height: float
    ) -> list[_BranchShape]:
        span = max(0.1, moment.end - moment.start)
        screen = QRectF(8, 8, width - 16, height - 16)
        labels: list[QRectF] = []
        shapes: list[_BranchShape] = []
        for i, word in enumerate(moment.line.words):
            seed = int(word.start * 1000)
            along = clamp(((word.start + word.end) / 2.0 - moment.start) / span, 0.04, 0.96)
            anchor = point_on(stem, along)
            side = -1.0 if i % 2 == 0 else 1.0
            if seeded(seed, 3) < 0.3:
                side = -side

            is_long = max(0.08, word.end - word.start) >= 1.6 * moment.average_length
            biggest = height * 0.034 * 1.75 * (1.8 if is_long else 1.0)
            label_w = len(word.text) * biggest * 0.58
            label_h = biggest * 1.2

            shape = _BranchShape(
                side=side,
                dx=(seeded(seed, 4) * 2.0 - 1.0) * 0.1 * width,
                dy=side * (0.75 + 0.5 * seeded(seed, 5)) * 0.26 * height,
            )
            rect = QRectF()
            for attempt in range(12):
                if attempt > 0:
                    flip = -side if attempt >= 8 else side
                    slide = float((attempt % 4) - 2) * 0.06 * width
                    reach = 0.26 * height * (0.75 + 0.15 * float(attempt % 8))
                    shape = _BranchShape(side=flip, dx=slide, dy=flip * reach)
                tip_x = anchor.x() + shape.dx
                tip_y = anchor.y() + shape.dy
                mid_y = tip_y + shape.side * (biggest * 0.9 + 9.6)
                rect = QRectF(tip_x - label_w / 2.0, mid_y - label_h / 2.0, label_w, label_h)
                if screen.contains(rect) and not any(lbl.adjusted(-8, -4, 8, 4).intersects(rect) for lbl in labels):
                    break
            labels.append(rect)
            shapes.append(shape)
        return shapes

    def _draw_branch(
        self,
        word: Word,
        shape: _BranchShape,
        moment: LineMoment,
        stem: list[QPointF],
        width: float,
        height: float,
        painter: QPainter,
    ) -> None:
        age = self.song_time - word.start
        length = max(0.08, word.end - word.start)
        q = clamp(age / length)
        if q <= 0.0:
            return

        span = max(0.1, moment.end - moment.start)
        along = clamp(((word.start + word.end) / 2.0 - moment.start) / span, 0.04, 0.96)
        anchor = point_on(stem, along)

        kick = landing_kick(age)
        dx = shape.dx
        dy = shape.dy * (1.0 + 0.35 * kick)
        tip = QPointF(anchor.x() + dx, anchor.y() + dy)
        ctrl = QPointF(anchor.x() + 0.4 * dx, anchor.y() + 0.85 * dy)

        curve: list[QPointF] = []
        for j in range(21):
            t = j / 20.0
            a = (1.0 - t) ** 2
            b = 2.0 * (1.0 - t) * t
            c = t * t
            curve.append(QPointF(a * anchor.x() + b * ctrl.x() + c * tip.x(), a * anchor.y() + b * ctrl.y() + c * tip.y()))

        grow = (1.0 - moment.fade_out) * (1.0 - (1.0 - q) ** 3)
        active = self.song_time >= word.start and self.song_time < word.end + 0.2
        pen = QPen(
            with_alpha(self.colors.highlight, 0.7 if active else 0.38 * 0.7),
            1.6,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(partial_path(curve, 0.0, grow))

        if not (grow > 0.95 or (0.0 < moment.fade_out < 0.5)):
            return

        painter.save()
        painter.setOpacity(1.0 - moment.fade_out)
        node_r = 3.0 * (1.0 + 0.35 * math.exp(-max(age, 0.0) / 0.12))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.colors.highlight if active else self.colors.text)
        painter.drawEllipse(tip, node_r, node_r)

        if active:
            phase = (max(age, 0.0) * 1.2) % 1.0
            ring_r = 3.0 * (1.0 + 4.5 * phase)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(with_alpha(self.colors.highlight, 0.8 * (1.0 - phase)), 1.8))
            painter.drawEllipse(tip, ring_r, ring_r)

        is_long = length >= 1.6 * moment.average_length
        label_size = height * 0.034 * self.lyric_scale * (1.75 if active else 1.0) * (1.8 if is_long else 1.0)
        label_pt = QPointF(tip.x(), tip.y() + shape.side * (label_size * 0.9 + 9.6))
        _draw_label(
            painter,
            word.text,
            label_pt,
            label_size,
            self.colors.text if active else self.colors.secondary,
            self.font,
            age,
            (1.0 if active else 0.7) * (1.0 - moment.fade_out),
        )
        painter.restore()

    def _draw_glyphs(self, painter: QPainter, width: float, height: float) -> None:
        glyphs = ["/", "<", ">", "·", "+", "—"]
        qf = monospace_font(height * 0.03, weight=QFont.Weight.Light)
        painter.save()
        painter.setFont(qf)
        painter.setPen(with_alpha(self.colors.text, 0.14))
        for i in range(8):
            u = seeded(700 + i, 1)
            v = seeded(700 + i, 2)
            x = u * width + width * 0.015 * math.sin(2.0 * math.pi * u + 0.11 * self.clock)
            y = v * height + height * 0.02 * math.sin(3.4 * math.pi * u + 0.09 * self.clock)
            glyph = glyphs[int(seeded(700 + i, 3) * 6) % 6]
            painter.drawText(QRectF(x - 20, y - 20, 40, 40), Qt.AlignmentFlag.AlignCenter, glyph)
        painter.restore()


@dataclass
class _WebNode:
    point: QPointF
    angle: float
    ring: int
    spoke: int


class WebPainter:
    """12-spoke, 4-ring spider web; each sung word spins a silk strand from the hub to its node."""

    rings = (0.30, 0.55, 0.78, 1.00)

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
        moment = current_moment(self.lines, self.song_time)
        if moment is None:
            return

        painter.save()
        painter.setOpacity(1.0 - moment.fade_out)
        painter.translate(
            height * 0.0076 * math.sin(0.4 * self.clock),
            height * 0.0076 * math.sin(0.31 * self.clock + 1.0),
        )

        center = QPointF(width / 2.0, height / 2.0)
        radius = height * 0.4
        seed = int(moment.start * 1000)
        nodes = self._web_nodes(seed, center, radius)

        # Faint spider web frame
        frame = QPainterPath()
        grid = {(n.spoke, n.ring): n.point for n in nodes}
        for spoke in range(12):
            frame.moveTo(center)
            frame.lineTo(grid[(spoke, 3)])
        for ring in range(4):
            frame.moveTo(grid[(0, ring)])
            for spoke in range(1, 12):
                frame.lineTo(grid[(spoke, ring)])
            frame.closeSubpath()

        painter.setPen(QPen(with_alpha(self.colors.text, 0.10), 0.8))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(frame)

        by_x = sorted(nodes, key=lambda n: n.point.x())
        words = moment.line.words
        for i, word in enumerate(words):
            slot = min(int((i + 0.5) * 48.0 / len(words)), 47)
            self._draw_strand(word, by_x[slot], center, radius, moment, height, painter)

        painter.restore()

    def _web_nodes(self, seed: int, center: QPointF, radius: float) -> list[_WebNode]:
        turn = 2.0 * math.pi * seeded(seed, 1)
        nodes: list[_WebNode] = []
        for spoke in range(12):
            angle = turn + 2.0 * math.pi * spoke / 12.0 + (seeded(seed, 10 + spoke) - 0.5) * 0.09
            for ring, scale in enumerate(self.rings):
                pt = QPointF(
                    center.x() + math.cos(angle) * radius * scale * 1.25,
                    center.y() + math.sin(angle) * radius * scale,
                )
                nodes.append(_WebNode(point=pt, angle=angle, ring=ring, spoke=spoke))
        return nodes

    def _draw_strand(
        self,
        word: Word,
        node: _WebNode,
        center: QPointF,
        radius: float,
        moment: LineMoment,
        height: float,
        painter: QPainter,
    ) -> None:
        age = self.song_time - word.start
        if age < 0.0:
            return
        length = max(0.08, word.end - word.start)
        q = 1.0 - (1.0 - clamp(age / length)) ** 3
        kick = 1.0 + 0.21 * landing_kick(age)
        active = self.song_time >= word.start and self.song_time < word.end + 0.2
        state = 1.0 if active else 0.26

        scale = self.rings[node.ring]
        sag_side = 1.0 if node.spoke % 2 == 0 else -1.0
        strand: list[QPointF] = []
        for j in range(13):
            t = j / 12.0
            dist = kick * scale * t * radius
            sag = 0.05 * radius * math.sin(math.pi * t) * kick * sag_side
            along_x = math.cos(node.angle) * dist * 1.25
            along_y = math.sin(node.angle) * dist
            across_x = -math.sin(node.angle) * sag
            across_y = math.cos(node.angle) * sag
            strand.append(QPointF(center.x() + along_x + across_x, center.y() + along_y + across_y))

        pen = QPen(
            with_alpha(self.colors.highlight, max(0.3, state) * 0.85),
            1.4,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(partial_path(strand, 0.0, q))

        if q < 0.85 or not strand:
            return

        end = strand[-1]
        node_r = 3.5 * (1.0 + 0.4 * math.exp(-age / 0.16))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.colors.highlight if active else with_alpha(self.colors.text, 0.6))
        painter.drawEllipse(end, node_r, node_r)

        if active:
            phase = (age * 1.2) % 1.0
            ring_r = 3.5 * (1.0 + 5.0 * phase)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(with_alpha(self.colors.highlight, 0.8 * (1.0 - phase)), 2.0))
            painter.drawEllipse(end, ring_r, ring_r)

        is_long = length >= 1.6 * moment.average_length
        label_size = height * 0.032 * self.lyric_scale * (1.8 if active else 1.0) * (1.6 if is_long else 1.0)
        outward = QPointF(
            end.x() + math.cos(node.angle) * (label_size * 0.9 + 10.0) * 1.25,
            end.y() + math.sin(node.angle) * (label_size * 0.9 + 10.0),
        )
        _draw_label(
            painter,
            word.text,
            outward,
            label_size,
            self.colors.text if active else self.colors.secondary,
            self.font,
            age,
            1.0 if active else 0.75,
        )
