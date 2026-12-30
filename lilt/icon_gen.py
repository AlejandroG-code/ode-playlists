"""Generates Ode's modern icon: luminous 'O' ring + lyric soundwave bars on an obsidian squircle."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

from .geometry import star_path


def render_icon_image(size: int = 512) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)

    scale = size / 1024.0
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(scale, scale)

    # Squircle tile (860x860 centered in 1024x1024)
    tile = QRectF(82, 82, 860, 860)
    clip = QPainterPath()
    clip.addRoundedRect(tile, 210, 210)
    painter.setClipPath(clip)

    # Rich deep obsidian-indigo backdrop
    bg = QLinearGradient(140, 82, 884, 942)
    bg.setColorAt(0.0, QColor(24, 20, 46, 255))
    bg.setColorAt(0.55, QColor(12, 11, 24, 255))
    bg.setColorAt(1.0, QColor(6, 6, 12, 255))
    painter.fillRect(tile, bg)

    # Ambient violet-magenta aurora glow behind the emblem
    aurora = QRadialGradient(QPointF(512, 512), 410)
    aurora.setColorAt(0.0, QColor(168, 92, 255, 95))
    aurora.setColorAt(0.48, QColor(255, 102, 168, 42))
    aurora.setColorAt(1.0, QColor(0, 0, 0, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(aurora)
    painter.drawEllipse(QPointF(512, 512), 410, 410)

    # Subtle glossy inner rim on the squircle
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(255, 255, 255, 28), 6.0))
    painter.drawRoundedRect(tile.adjusted(3, 3, -3, -3), 207, 207)

    # Luminous 'O' ring (violet -> coral pink -> warm gold)
    ring_rect = QRectF(248, 248, 528, 528)
    ring_grad = QConicalGradient(QPointF(512, 512), 45)
    ring_grad.setColorAt(0.00, QColor(255, 107, 169, 255))  # coral pink
    ring_grad.setColorAt(0.28, QColor(255, 184, 108, 255))  # warm gold
    ring_grad.setColorAt(0.55, QColor(124, 92, 255, 255))   # electric violet
    ring_grad.setColorAt(0.82, QColor(92, 184, 255, 255))   # cyan accent
    ring_grad.setColorAt(1.00, QColor(255, 107, 169, 255))

    # Outer soft bloom under the 'O' ring
    painter.setPen(QPen(QColor(255, 110, 175, 55), 86.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawEllipse(ring_rect)

    # Crisp main 'O' ring
    painter.setPen(QPen(ring_grad, 54.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawEllipse(ring_rect)

    # Three centered minimalist lyric/soundwave pill bars inside the 'O'
    bar_w = 42.0
    bars = (
        (-86.0, 136.0, 225),
        (0.0, 236.0, 255),
        (86.0, 164.0, 235),
    )
    painter.setPen(Qt.PenStyle.NoPen)
    for dx, bh, alpha in bars:
        # Soft glow behind each bar
        painter.setBrush(QColor(255, 140, 200, 65))
        painter.drawRoundedRect(
            QRectF(512 + dx - bar_w / 2.0 - 8, 512 - bh / 2.0 - 8, bar_w + 16, bh + 16),
            (bar_w + 16) / 2.0,
            (bar_w + 16) / 2.0,
        )
        painter.setBrush(QColor(255, 255, 255, alpha))
        painter.drawRoundedRect(
            QRectF(512 + dx - bar_w / 2.0, 512 - bh / 2.0, bar_w, bh),
            bar_w / 2.0,
            bar_w / 2.0,
        )

    # Delicate 4-point spark accent at upper-right of the ring
    spark_c = QPointF(742, 276)
    sg = QRadialGradient(spark_c, 70)
    sg.setColorAt(0.0, QColor(255, 210, 170, 160))
    sg.setColorAt(1.0, QColor(255, 210, 170, 0))
    painter.setBrush(sg)
    painter.drawEllipse(spark_c, 70, 70)
    painter.setBrush(QColor(255, 255, 255, 245))
    painter.drawPath(star_path(spark_c, 42.0))

    painter.end()
    return img


def make_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (32, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(render_icon_image(sz)))
    return icon


def save_icon_png(path: str | Path, size: int = 512) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    render_icon_image(size).save(str(p), "PNG")
