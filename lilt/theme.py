"""Colours, fonts, and album-art palette derivation."""

from __future__ import annotations

import colorsys
import io
import urllib.parse
import urllib.request
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PySide6.QtGui import QColor, QFont


class Theme:
    default_text = "#FFFFFFFF"       # the word being sung
    default_highlight = "#FFFFFFFF"  # stars, ring, links
    default_secondary = "#FFFFFFB3"  # words already sung (white at 70%)


class LyricFont(str, Enum):
    SANS = "Sans"
    ROUNDED = "Rounded"
    SERIF = "Serif"
    HELVETICA = "Helvetica"

    def qfont(self, size: float, weight: QFont.Weight = QFont.Weight.DemiBold) -> QFont:
        size = max(size, 1.0)
        if self == LyricFont.SANS:
            f = QFont("Inter")
            f.setStyleHint(QFont.StyleHint.SansSerif)
        elif self == LyricFont.ROUNDED:
            f = QFont("Nunito")
            f.setStyleHint(QFont.StyleHint.SansSerif)
        elif self == LyricFont.SERIF:
            f = QFont("Noto Serif")
            f.setStyleHint(QFont.StyleHint.Serif)
        else:
            f = QFont("Nimbus Sans")
            f.setStyleHint(QFont.StyleHint.Helvetica)
        f.setPointSizeF(size * 0.75)  # Qt pointSize ~ 0.75 * pixelSize at 96dpi; use pixelSize for exactness
        f.setPixelSize(max(1, int(round(size))))
        f.setWeight(weight)
        return f

    @classmethod
    def from_name(cls, name: str) -> "LyricFont":
        for item in cls:
            if item.value == name:
                return item
        # Compatibility with macOS font names
        compat = {
            "SF Pro": cls.SANS,
            "SF Rounded": cls.ROUNDED,
            "New York": cls.SERIF,
            "Helvetica Neue": cls.HELVETICA,
        }
        return compat.get(name, cls.SANS)


def monospace_font(size: float, weight: QFont.Weight = QFont.Weight.Bold) -> QFont:
    f = QFont("JetBrains Mono")
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setFixedPitch(True)
    f.setPixelSize(max(1, int(round(max(size, 1.0)))))
    f.setWeight(weight)
    return f


@dataclass(frozen=True)
class LyricColors:
    text: QColor
    highlight: QColor
    secondary: QColor


def color_from_hex(hex_str: str) -> QColor:
    """'#RRGGBBAA' or '#RRGGBB' to QColor; white if malformed."""
    digits = hex_str[1:] if hex_str.startswith("#") else hex_str
    if len(digits) == 6:
        digits += "FF"
    if len(digits) != 8:
        return QColor(255, 255, 255, 255)
    try:
        value = int(digits, 16)
    except ValueError:
        return QColor(255, 255, 255, 255)
    r = (value >> 24) & 0xFF
    g = (value >> 16) & 0xFF
    b = (value >> 8) & 0xFF
    a = value & 0xFF
    return QColor(r, g, b, a)


def hex_from_color(color: QColor) -> str:
    return f"#{color.red():02X}{color.green():02X}{color.blue():02X}{color.alpha():02X}"


def with_alpha(color: QColor, alpha: float) -> QColor:
    c = QColor(color)
    a = max(0.0, min(1.0, alpha))
    c.setAlphaF(c.alphaF() * a)
    return c


def readable_on(color: QColor) -> QColor:
    """Black or white, whichever reads better on the given colour."""
    brightness = 0.299 * color.redF() + 0.587 * color.greenF() + 0.114 * color.blueF()
    return QColor(0, 0, 0, 255) if brightness > 0.6 else QColor(255, 255, 255, 255)


def _blend_with_white(r: float, g: float, b: float, fraction: float, alpha: float = 1.0) -> QColor:
    nr = r + (1.0 - r) * fraction
    ng = g + (1.0 - g) * fraction
    nb = b + (1.0 - b) * fraction
    c = QColor()
    c.setRgbF(nr, ng, nb, alpha)
    return c


@dataclass(frozen=True)
class AlbumPalette:
    """Lyric colours made from an album's palette, tuned to read on a black stage."""

    text: QColor
    highlight: QColor
    secondary: QColor

    @classmethod
    def from_hexes(cls, hexes: list[str]) -> "AlbumPalette | None":
        best_hsv: tuple[float, float, float] | None = None
        best_vividness = -1.0
        for raw in hexes:
            h = raw.lstrip("#")
            if len(h) != 6:
                continue
            try:
                val = int(h, 16)
            except ValueError:
                continue
            r = ((val >> 16) & 0xFF) / 255.0
            g = ((val >> 8) & 0xFF) / 255.0
            b = (val & 0xFF) / 255.0
            hue, sat, bri = colorsys.rgb_to_hsv(r, g, b)
            vividness = sat * bri
            if vividness > best_vividness:
                best_vividness = vividness
                best_hsv = (hue, sat, bri)

        if best_hsv is None:
            return None

        hue, sat, bri = best_hsv
        vr, vg, vb = colorsys.hsv_to_rgb(hue, min(sat, 0.85), max(bri, 0.80))
        highlight = QColor()
        highlight.setRgbF(vr, vg, vb, 1.0)
        text = _blend_with_white(vr, vg, vb, 0.65, 1.0)
        secondary = _blend_with_white(vr, vg, vb, 0.40, 0.70)
        return cls(text=text, highlight=highlight, secondary=secondary)

    @classmethod
    def from_art_url(cls, art_url: str) -> "AlbumPalette | None":
        """Extract dominant swatches from a local file:// or remote http(s):// album art URL."""
        if not art_url:
            return None
        try:
            from PIL import Image
        except ImportError:
            return None

        raw_bytes: bytes | None = None
        try:
            parsed = urllib.parse.urlparse(art_url)
            if parsed.scheme == "file":
                path = Path(urllib.parse.unquote(parsed.path))
                if path.exists():
                    raw_bytes = path.read_bytes()
            elif parsed.scheme in ("http", "https"):
                req = urllib.request.Request(
                    art_url,
                    headers={"User-Agent": "Ode/1.0"},
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    raw_bytes = resp.read(2_000_000)
            elif Path(art_url).exists():
                raw_bytes = Path(art_url).read_bytes()
        except Exception:
            return None

        if not raw_bytes:
            return None

        try:
            img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            img.thumbnail((64, 64))
            quantized = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
            palette = quantized.getpalette() or []
            counts = quantized.getcolors() or []
            hexes: list[str] = []
            for _count, idx in sorted(counts, reverse=True)[:8]:
                base = idx * 3
                if base + 2 < len(palette):
                    r, g, b = palette[base], palette[base + 1], palette[base + 2]
                    hexes.append(f"{r:02x}{g:02x}{b:02x}")
            return cls.from_hexes(hexes)
        except Exception:
            return None
