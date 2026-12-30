"""Deterministic pseudo-random helpers, easing curves, and 2D geometry."""

from __future__ import annotations

import math
from typing import Sequence

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainterPath

_MASK64 = (1 << 64) - 1


def clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def smoothstep(value: float) -> float:
    """Eases 0..1 in and out (slow, fast, slow), clamping outside that range."""
    x = clamp(value)
    return x * x * (3.0 - 2.0 * x)


def seeded(a: int, b: int) -> float:
    """Repeatable [0, 1) value for a pair of integers (exact match to Swift Lilt)."""
    x = ((a * 92821) + (b * 68917) + 1) & _MASK64
    x ^= x >> 33
    x = (x * 0xFF51AFD7ED558CCD) & _MASK64
    x ^= x >> 33
    x = (x * 0xC4CEB9FE1A85EC53) & _MASK64
    x ^= x >> 33
    return float(x % 1_000_000) / 1_000_000.0


def stable_seed(text: str) -> int:
    """Repeatable djb2 hash for a string id."""
    h = 5381
    for byte in text.encode("utf-8"):
        h = ((h * 33) + byte) & _MASK64
    # Convert to signed 64-bit equivalent as Swift Int
    if h >= (1 << 63):
        h -= 1 << 64
    return h


def landing_kick(age: float) -> float:
    """Damped landing spring: starts at -1, swings, settles in ~0.5 s."""
    if age < 0.0:
        return 0.0
    return math.exp(-age / 0.16) * math.cos(15.0 * age + math.pi)


def segments_cross(a1: QPointF, a2: QPointF, b1: QPointF, b2: QPointF) -> bool:
    """True when segment a1-a2 properly crosses segment b1-b2."""
    def side(p: QPointF, q: QPointF, r: QPointF) -> float:
        return (q.x() - p.x()) * (r.y() - p.y()) - (q.y() - p.y()) * (r.x() - p.x())

    d1 = side(b1, b2, a1)
    d2 = side(b1, b2, a2)
    d3 = side(a1, a2, b1)
    d4 = side(a1, a2, b2)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
        (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
    )


def segment_hits_rect(p1: QPointF, p2: QPointF, rect: QRectF) -> bool:
    """True when segment p1-p2 enters or crosses the rectangle."""
    if rect.contains(p1) or rect.contains(p2):
        return True
    corners = (
        QPointF(rect.left(), rect.top()),
        QPointF(rect.right(), rect.top()),
        QPointF(rect.right(), rect.bottom()),
        QPointF(rect.left(), rect.bottom()),
    )
    for edge in range(4):
        if segments_cross(p1, p2, corners[edge], corners[(edge + 1) % 4]):
            return True
    return False


def point_on(points: Sequence[QPointF], t: float) -> QPointF:
    """Interpolate a point along a polyline at normalized parameter t in [0, 1]."""
    n = len(points)
    if n == 0:
        return QPointF(0.0, 0.0)
    if n == 1:
        return points[0]
    x = clamp(t) * (n - 1)
    i = min(int(x), n - 2)
    f = x - i
    p0, p1 = points[i], points[i + 1]
    return QPointF(p0.x() + (p1.x() - p0.x()) * f, p0.y() + (p1.y() - p0.y()) * f)


def partial_path(points: Sequence[QPointF], start_t: float, end_t: float) -> QPainterPath:
    """A polyline from fraction `start_t` to `end_t` of its length (both 0..1)."""
    path = QPainterPath()
    if len(points) < 2 or end_t <= start_t:
        return path
    segments = float(len(points) - 1)
    path.moveTo(point_on(points, start_t))
    first_corner = int(math.floor(clamp(start_t) * segments)) + 1
    last_corner = int(math.ceil(clamp(end_t) * segments)) - 1
    if first_corner <= last_corner:
        for corner in range(first_corner, min(last_corner + 1, len(points))):
            path.lineTo(points[corner])
    path.lineTo(point_on(points, end_t))
    return path


def star_path(center: QPointF, radius: float) -> QPainterPath:
    """A four-point star: tips on the axes, inner corners at 34% of the radius on diagonals."""
    inner = 0.34 * radius
    cx, cy = center.x(), center.y()
    path = QPainterPath()
    path.moveTo(cx + radius, cy)
    path.lineTo(cx + inner, cy + inner)
    path.lineTo(cx, cy + radius)
    path.lineTo(cx - inner, cy + inner)
    path.lineTo(cx - radius, cy)
    path.lineTo(cx - inner, cy - inner)
    path.lineTo(cx, cy - radius)
    path.lineTo(cx + inner, cy - inner)
    path.closeSubpath()
    return path
