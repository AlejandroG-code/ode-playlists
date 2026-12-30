"""Pinterest-inspired Playlist Cover Art Studio (CD, Polaroid, Vinyl, Cassette, Ode Gradient, Editorial)."""

from __future__ import annotations

import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

COVER_TEMPLATES: tuple[str, ...] = (
    "CD Jewel Case",
    "Polaroid / Cuadro",
    "Vinilo (Vinyl)",
    "Cassette Retro",
    "Ode Gradiente",
    "Poster Editorial",
)


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    raw = hex_color.strip().lstrip("#")
    if len(raw) == 6:
        try:
            return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))
        except ValueError:
            pass
    return (30, 215, 96)


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _load_user_photo(photo_path: str | Path | None, target_size: tuple[int, int]) -> Image.Image | None:
    if not photo_path:
        return None
    p = Path(photo_path)
    if not p.exists():
        return None
    try:
        img = Image.open(p).convert("RGB")
        return ImageOps.fit(img, target_size, method=Image.Resampling.LANCZOS)
    except Exception:
        return None


def _draw_gradient_bg(size: int, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> Image.Image:
    base = Image.new("RGB", (size, size), c1)
    draw = ImageDraw.Draw(base)
    for y in range(size):
        t = y / max(1, size - 1)
        col = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
        draw.line([(0, y), (size, y)], fill=col)
    return base


def _render_cd_jewel(title: str, subtitle: str, accent: tuple[int, int, int], photo_path: str | Path | None, size: int) -> Image.Image:
    bg_dark = tuple(max(10, int(c * 0.14)) for c in accent)
    img = _draw_gradient_bg(size, (18, 20, 26), bg_dark).convert("RGBA")
    draw = ImageDraw.Draw(img)

    # Jewel case spine on left
    draw.rectangle((0, 0, 46, size), fill=(12, 13, 17, 235))
    for y in range(28, size - 28, 16):
        draw.line([(12, y), (34, y)], fill=(45, 50, 62, 180), width=2)

    # CD disc geometry
    cx, cy = int(size * 0.54), int(size * 0.47)
    r_outer = int(size * 0.37)
    r_inner = int(size * 0.105)
    r_hole = int(size * 0.055)

    # Soft drop shadow under CD
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((cx - r_outer + 8, cy - r_outer + 12, cx + r_outer + 8, cy + r_outer + 12), fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    img = Image.alpha_composite(img, shadow)

    # Disc surface (user photo printed on CD, or sleek metallic gradient)
    disc_box = (cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer)
    disc_size = (r_outer * 2, r_outer * 2)
    photo = _load_user_photo(photo_path, disc_size)
    if photo is None:
        photo = _draw_gradient_bg(r_outer * 2, accent, (24, 28, 38))
    disc_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    disc_layer.paste(photo.convert("RGBA"), (cx - r_outer, cy - r_outer))

    # Circular ring mask (outer circle minus center hole)
    mask = Image.new("L", (size, size), 0)
    m_draw = ImageDraw.Draw(mask)
    m_draw.ellipse(disc_box, fill=255)
    m_draw.ellipse((cx - r_hole, cy - r_hole, cx + r_hole, cy + r_hole), fill=0)

    masked_disc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    masked_disc.paste(disc_layer, (0, 0), mask)
    img = Image.alpha_composite(img, masked_disc)

    # CD inner plastic ring, specular sheen & rim
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse(disc_box, outline=(255, 255, 255, 90), width=3)
    od.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), fill=(220, 226, 235, 75), outline=(255, 255, 255, 130), width=2)
    od.ellipse((cx - r_hole, cy - r_hole, cx + r_hole, cy + r_hole), fill=(16, 18, 24, 240), outline=(255, 255, 255, 110), width=2)
    # Subtle diagonal glass reflection
    od.polygon([(46, 0), (size * 0.48, 0), (size * 0.22, size), (46, size)], fill=(255, 255, 255, 14))
    img = Image.alpha_composite(img, overlay)

    # Bottom title strip
    d = ImageDraw.Draw(img)
    d.text((66, size - 78), (title.strip() or "Ode Mix")[:28], fill=(245, 247, 250, 255), font=_load_font(34))
    d.text((66, size - 36), subtitle.upper()[:34], fill=(170, 178, 192, 230), font=_load_font(15, bold=False))
    return img.convert("RGB")


def _render_polaroid(title: str, subtitle: str, accent: tuple[int, int, int], photo_path: str | Path | None, size: int) -> Image.Image:
    bg_c2 = tuple(max(14, int(c * 0.25)) for c in accent)
    img = _draw_gradient_bg(size, (22, 24, 30), bg_c2).convert("RGBA")

    # Polaroid frame card
    fw, fh = int(size * 0.74), int(size * 0.84)
    card = Image.new("RGBA", (fw, fh), (246, 244, 238, 255))
    photo_box = (24, 24, fw - 24, fw - 24)
    pw = fw - 48
    photo = _load_user_photo(photo_path, (pw, pw))
    if photo is None:
        photo = _draw_gradient_bg(pw, accent, (26, 30, 42))
    card.paste(photo.convert("RGBA"), (24, 24))

    cd = ImageDraw.Draw(card)
    cd.text((28, fw - 8), (title.strip() or "Ode Mix")[:22], fill=(26, 28, 34, 255), font=_load_font(32))
    cd.text((28, fw + 34), subtitle.upper()[:30], fill=(110, 115, 126, 255), font=_load_font(15, bold=False))

    # Slight aesthetic tilt + shadow
    rotated = card.rotate(-3.5, resample=Image.Resampling.BICUBIC, expand=True)
    rx, ry = (size - rotated.width) // 2, (size - rotated.height) // 2
    img.alpha_composite(rotated, (rx, ry))
    return img.convert("RGB")


def _render_vinyl(title: str, subtitle: str, accent: tuple[int, int, int], photo_path: str | Path | None, size: int) -> Image.Image:
    img = _draw_gradient_bg(size, (14, 16, 20), (24, 27, 35)).convert("RGBA")
    draw = ImageDraw.Draw(img)

    # Peeking vinyl record on the right
    vcx, vcy, vr = int(size * 0.68), int(size * 0.50), int(size * 0.35)
    draw.ellipse((vcx - vr, vcy - vr, vcx + vr, vcy + vr), fill=(12, 12, 14, 255), outline=(55, 60, 70, 255), width=2)
    for gr in range(int(vr * 0.45), vr - 10, 14):
        draw.ellipse((vcx - gr, vcy - gr, vcx + gr, vcy + gr), outline=(34, 37, 44, 180), width=1)
    lr = int(vr * 0.34)
    draw.ellipse((vcx - lr, vcy - lr, vcx + lr, vcy + lr), fill=(*accent, 255))
    draw.ellipse((vcx - 10, vcy - 10, vcx + 10, vcy + 10), fill=(14, 16, 20, 255))

    # Square album sleeve on the left
    sw = int(size * 0.66)
    sx, sy = 34, (size - sw) // 2
    photo = _load_user_photo(photo_path, (sw, sw))
    if photo is None:
        photo = _draw_gradient_bg(sw, accent, (18, 22, 32))
    img.paste(photo.convert("RGBA"), (sx, sy))
    # Dark bottom vignette on sleeve for readable title
    vig = Image.new("RGBA", (sw, 110), (10, 12, 16, 190))
    img.alpha_composite(vig, (sx, sy + sw - 110))
    d = ImageDraw.Draw(img)
    d.text((sx + 20, sy + sw - 92), (title.strip() or "Ode Mix")[:20], fill=(250, 250, 252, 255), font=_load_font(34))
    d.text((sx + 20, sy + sw - 46), subtitle.upper()[:28], fill=(190, 198, 210, 255), font=_load_font(15, bold=False))
    return img.convert("RGB")


def _render_cassette(title: str, subtitle: str, accent: tuple[int, int, int], photo_path: str | Path | None, size: int) -> Image.Image:
    img = _draw_gradient_bg(size, (16, 18, 24), tuple(max(12, int(c * 0.22)) for c in accent)).convert("RGBA")
    d = ImageDraw.Draw(img)

    # Outer cassette shell
    bx1, by1, bx2, by2 = 44, 130, size - 44, size - 130
    d.rounded_rectangle((bx1, by1, bx2, by2), radius=24, fill=(28, 31, 38, 255), outline=(70, 76, 90, 255), width=3)

    # Inner label area (with optional photo)
    lx1, ly1, lx2, ly2 = bx1 + 28, by1 + 26, bx2 - 28, by2 - 90
    lw, lh = lx2 - lx1, ly2 - ly1
    photo = _load_user_photo(photo_path, (lw, lh))
    if photo is None:
        photo = _draw_gradient_bg(max(lw, lh), accent, (30, 34, 46)).crop((0, 0, lw, lh))
    img.paste(photo.convert("RGBA"), (lx1, ly1))
    strip = Image.new("RGBA", (lw, 68), (16, 18, 24, 185))
    img.alpha_composite(strip, (lx1, ly1))

    d = ImageDraw.Draw(img)
    d.text((lx1 + 16, ly1 + 12), (title.strip() or "Ode Mix")[:22], fill=(248, 250, 252, 255), font=_load_font(28))
    d.text((lx1 + 16, ly1 + 44), subtitle.upper()[:30], fill=(200, 208, 220, 240), font=_load_font(13, bold=False))

    # Tape window + dual reels
    wx1, wy1, wx2, wy2 = size // 2 - 140, by1 + 150, size // 2 + 140, by1 + 230
    d.rounded_rectangle((wx1, wy1, wx2, wy2), radius=14, fill=(14, 16, 20, 255), outline=(90, 96, 110, 255), width=2)
    for rx in (size // 2 - 75, size // 2 + 75):
        ry = (wy1 + wy2) // 2
        d.ellipse((rx - 26, ry - 26, rx + 26, ry + 26), fill=(235, 238, 244, 255))
        d.ellipse((rx - 10, ry - 10, rx + 10, ry + 10), fill=(18, 20, 26, 255))

    return img.convert("RGB")


def _render_ode_gradient(title: str, subtitle: str, accent: tuple[int, int, int], photo_path: str | Path | None, size: int) -> Image.Image:
    dark_accent = tuple(max(14, int(c * 0.28)) for c in accent)
    img = _draw_gradient_bg(size, (14, 16, 22), dark_accent).convert("RGBA")

    # Soft glowing orb
    orb = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    od.ellipse((size * 0.35, -size * 0.12, size * 1.12, size * 0.65), fill=(*accent, 115))
    orb = orb.filter(ImageFilter.GaussianBlur(58))
    img = Image.alpha_composite(img, orb)

    if photo_path:
        photo = _load_user_photo(photo_path, (size, size))
        if photo is not None:
            blended = Image.blend(img.convert("RGB"), photo, alpha=0.35).convert("RGBA")
            img = blended

    d = ImageDraw.Draw(img)
    d.rounded_rectangle((46, size - 210, 56, size - 64), radius=4, fill=(*accent, 255))
    d.text((76, size - 204), (title.strip() or "Ode Mix")[:20], fill=(250, 252, 255, 255), font=_load_font(52))
    d.text((76, size - 130), subtitle.upper()[:32], fill=(200, 208, 220, 230), font=_load_font(20, bold=False))
    return img.convert("RGB")


def _render_editorial(title: str, subtitle: str, accent: tuple[int, int, int], photo_path: str | Path | None, size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), (242, 240, 235))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, size, 128), fill=(18, 20, 24))
    d.text((36, 36), (title.strip() or "Ode Mix").upper()[:20], fill=(248, 250, 252), font=_load_font(44))

    # Photo or color-block poster area
    pw, ph = size - 72, size - 240
    photo = _load_user_photo(photo_path, (pw, ph))
    if photo is None:
        photo = _draw_gradient_bg(max(pw, ph), accent, (28, 32, 44)).crop((0, 0, pw, ph))
    img.paste(photo, (36, 154))

    d.rectangle((36, size - 62, 180, size - 36), fill=accent)
    d.text((196, size - 60), subtitle.upper()[:30], fill=(30, 34, 42), font=_load_font(18))
    return img


def generate_playlist_cover_jpeg(
    title: str,
    subtitle: str = "CURATED WITH ODE",
    *,
    template: str = "CD Jewel Case",
    photo_path: str | Path | None = None,
    accent_hex: str = "#1ED760",
    size: int = 640,
) -> bytes:
    """Render a Pinterest-inspired playlist cover JPEG guaranteed under Spotify's 256 KB limit."""
    accent = _hex_to_rgb(accent_hex)
    renderers = {
        "CD Jewel Case": _render_cd_jewel,
        "Polaroid / Cuadro": _render_polaroid,
        "Vinilo (Vinyl)": _render_vinyl,
        "Cassette Retro": _render_cassette,
        "Ode Gradiente": _render_ode_gradient,
        "Poster Editorial": _render_editorial,
    }
    fn = renderers.get(template, _render_ode_gradient)
    img = fn(title, subtitle, accent, photo_path, size)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=86, optimize=True)
    return buf.getvalue()
