"""Word-to-icon matcher and crisp vector icon renderer for Visual styles."""

from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

# Common filler words that never get an icon (identical to macOS Lilt).
STOP_WORDS: set[str] = {
    "the", "and", "but", "for", "nor", "yet", "you", "your", "yours", "she", "her", "hers", "him", "his",
    "they", "them", "their", "our", "ours", "its", "this", "that", "these", "those", "what", "who", "whom",
    "which", "when", "where", "why", "how", "all", "any", "some", "too", "very", "just", "not", "now",
    "then", "than", "here", "there", "with", "without", "from", "into", "onto", "upon", "about", "over",
    "under", "again", "once", "only", "own", "same", "such", "can", "will", "would", "could", "should",
    "might", "must", "shall", "was", "were", "are", "been", "being", "have", "has", "had", "does", "did",
    "doing", "got", "get", "gets", "let", "lets", "yeah", "yea", "ooh", "ohh", "uh", "huh", "hey", "nah",
    "gonna", "wanna", "gotta", "aint", "dont", "cant", "wont", "didnt", "isnt", "wasnt", "im", "ive",
    "ill", "youre", "theyre", "thats", "whats", "like", "know", "say", "said", "tell", "make", "made",
    "way", "thing", "things", "something", "nothing", "everything", "anything", "one", "out", "off",
}

# Semantic groups mapping lyric vocabulary (including Spanish & English!) to vector icon keys.
_ICON_GROUPS: dict[str, list[str]] = {
    "heart": [
        "heart", "love", "darling", "baby", "sweetheart", "honey", "kiss", "romance", "crush",
        "feel", "feeling", "soul", "adore", "lover", "beloved", "passion", "cherish", "amor",
        "corazon", "querer", "beso", "amar", "cariño", "carino", "pulse", "heartbeat",
    ],
    "heart_broken": [
        "heartbreak", "broken", "break", "shatter", "hurt", "pain", "ache", "bleed", "scar",
        "cry", "crying", "tear", "tears", "weep", "sob", "lonely", "alone", "miss", "dolor",
    ],
    "star": [
        "star", "stars", "constellation", "galaxy", "universe", "cosmos", "space", "heaven",
        "celestial", "shine", "shining", "bright", "glow", "spark", "sparkle", "twinkle",
        "estrella", "brillar", "cielo", "dream", "dreaming", "wish", "magic", "wonder",
    ],
    "moon": [
        "moon", "moonlight", "lunar", "night", "midnight", "tonight", "dark", "darkness",
        "shadow", "sleep", "asleep", "slumber", "luna", "noche", "oscuro", "eclipse",
    ],
    "sun": [
        "sun", "sunlight", "sunshine", "sunrise", "sunset", "dawn", "morning", "day", "daylight",
        "summer", "warm", "gold", "golden", "light", "lights", "sol", "dia", "luz", "amanecer",
    ],
    "fire": [
        "fire", "flame", "flames", "burn", "burning", "hot", "heat", "blaze", "inferno",
        "smoke", "ash", "ashes", "ember", "ignite", "fuego", "llama", "arder", "calor",
    ],
    "bolt": [
        "lightning", "thunder", "storm", "electric", "electricity", "shock", "energy", "power",
        "flash", "strike", "fast", "speed", "rush", "wild", "rayo", "trueno", "tormenta",
    ],
    "drop": [
        "rain", "raining", "water", "ocean", "sea", "wave", "waves", "river", "drown", "swim",
        "blood", "poison", "drink", "wine", "champagne", "lluvia", "agua", "mar", "oceano",
    ],
    "cloud": [
        "cloud", "clouds", "sky", "skies", "mist", "fog", "haze", "float", "floating", "drift",
        "air", "wind", "breeze", "breath", "breathe", "nube", "viento", "aire",
    ],
    "eye": [
        "eye", "eyes", "see", "seen", "look", "looking", "watch", "watching", "stare", "blind",
        "vision", "mirror", "view", "sight", "ojos", "mirar", "ver", "mirada",
    ],
    "music": [
        "music", "song", "sing", "singing", "sang", "sung", "melody", "rhythm", "beat", "dance",
        "dancing", "sound", "voice", "radio", "stereo", "guitar", "piano", "drum", "symphony",
        "musica", "cancion", "cantar", "bailar", "ritmo", "voz",
    ],
    "crown": [
        "king", "queen", "crown", "royal", "throne", "gold", "rich", "glory", "win", "winner",
        "champion", "god", "angel", "rey", "reina", "corona",
    ],
    "clock": [
        "time", "clock", "hour", "hours", "minute", "second", "forever", "never", "always",
        "wait", "waiting", "late", "early", "yesterday", "tomorrow", "moment", "past", "future",
        "tiempo", "reloj", "siempre", "nunca", "esperar", "mañana", "ayer",
    ],
    "key": [
        "key", "lock", "locked", "door", "open", "close", "secret", "escape", "free", "freedom",
        "cage", "prison", "llave", "puerta", "libre", "secreto",
    ],
    "home": [
        "home", "house", "room", "city", "town", "street", "road", "bridge", "world", "earth",
        "place", "back", "stay", "casa", "ciudad", "calle", "mundo", "tierra",
    ],
    "wing": [
        "fly", "flying", "flight", "wing", "wings", "bird", "angel", "heaven", "high", "soar",
        "fall", "falling", "jump", "volar", "alas", "caer", "alto",
    ],
    "flower": [
        "flower", "rose", "roses", "bloom", "petal", "garden", "spring", "tree", "leaf", "forest",
        "woods", "wildflower", "flor", "rosa", "jardin", "bosque",
    ],
    "diamond": [
        "diamond", "diamonds", "crystal", "glass", "ice", "cold", "freeze", "frozen", "snow",
        "winter", "silver", "jewel", "ring", "diamante", "hielo", "frio", "nieve", "cristal",
    ],
    "skull": [
        "dead", "death", "die", "dying", "kill", "ghost", "haunt", "devil", "demon", "hell",
        "grave", "bone", "bones", "sin", "curse", "muerte", "morir", "fantasma", "diablo",
    ],
    "hand": [
        "hand", "hands", "hold", "holding", "touch", "reach", "grab", "shake", "wave", "finger",
        "mano", "manos", "tocar", "abrazar", "hug", "embrace",
    ],
    "car": [
        "car", "drive", "driving", "ride", "riding", "wheel", "highway", "train", "plane",
        "ship", "boat", "sail", "run", "running", "walk", "walking", "step", "move", "coche",
        "auto", "correr", "caminar", "viaje",
    ],
    "phone": [
        "call", "calling", "phone", "ring", "ringing", "text", "message", "letter", "write",
        "word", "words", "name", "named", "speak", "talk", "whisper", "scream", "shout",
        "llamar", "telefono", "mensaje", "palabras", "nombre",
    ],
    "infinity": [
        "forever", "eternal", "endless", "infinite", "loop", "circle", "round", "around",
        "turn", "spin", "spinning", "again", "eternity", "infinito",
    ],
}


class WordIcons:
    """Matches lyric words to crisp built-in vector icon names."""

    def __init__(self) -> None:
        self._index: dict[str, str] = {}
        self._cache: dict[str, str] = {}
        for icon_name, terms in _ICON_GROUPS.items():
            for term in terms:
                self._index.setdefault(term.lower(), icon_name)

    def symbol(self, word: str) -> str | None:
        clean = "".join(ch for ch in word.lower() if ch.isalpha())
        if len(clean) <= 2 or clean in STOP_WORDS:
            return None
        cached = self._cache.get(clean)
        if cached is not None:
            return cached or None
        found = self._lookup(self._candidates(clean))
        self._cache[clean] = found or ""
        return found

    def warm(self, lines) -> None:
        for line in lines:
            for word in line.words:
                self.symbol(word.text)

    def _lookup(self, terms: list[str]) -> str | None:
        for term in terms:
            hit = self._index.get(term)
            if hit:
                return hit
        return None

    @staticmethod
    def _candidates(word: str) -> list[str]:
        forms = [word]
        if word.endswith("s"):
            forms.append(word[:-1])
        if word.endswith("es") and len(word) > 3:
            forms.append(word[:-2])
        if word.endswith("ies") and len(word) > 4:
            forms.append(word[:-3] + "y")
        if word.endswith("ing") and len(word) > 4:
            stem = word[:-3]
            forms.extend([stem, stem + "e"])
        if word.endswith("ed") and len(word) > 3:
            stem = word[:-2]
            forms.extend([stem, stem + "e"])
        if word.endswith("in") and len(word) > 3:
            forms.append(word + "g")
        return [f for f in forms if len(f) >= 2]


SHARED_WORD_ICONS = WordIcons()


def draw_vector_icon(painter: QPainter, name: str, center: QPointF, size: float, color: QColor) -> None:
    """Draws a crisp monochrome vector icon centered at `center` with diameter `size`."""
    painter.save()
    painter.translate(center)
    r = size * 0.45
    pen = QPen(color, max(1.6, size * 0.085), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(color)

    if name == "heart":
        path = QPainterPath()
        path.moveTo(0, r * 0.85)
        path.cubicTo(-r * 1.25, r * 0.1, -r * 1.05, -r * 0.95, 0, -r * 0.35)
        path.cubicTo(r * 1.05, -r * 0.95, r * 1.25, r * 0.1, 0, r * 0.85)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "heart_broken":
        path = QPainterPath()
        path.moveTo(0, r * 0.85)
        path.cubicTo(-r * 1.25, r * 0.1, -r * 1.05, -r * 0.95, 0, -r * 0.35)
        path.cubicTo(r * 1.05, -r * 0.95, r * 1.25, r * 0.1, 0, r * 0.85)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        crack = QPainterPath()
        crack.moveTo(0, -r * 0.35)
        crack.lineTo(-r * 0.18, 0)
        crack.lineTo(r * 0.15, r * 0.3)
        crack.lineTo(0, r * 0.82)
        painter.drawPath(crack)
    elif name == "star":
        path = QPainterPath()
        inner = r * 0.36
        for i in range(8):
            ang = i * math.pi / 4.0
            rad = r if i % 2 == 0 else inner
            pt = QPointF(math.cos(ang) * rad, math.sin(ang) * rad)
            if i == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "moon":
        outer = QPainterPath()
        outer.addEllipse(QPointF(0, 0), r * 0.9, r * 0.9)
        cut = QPainterPath()
        cut.addEllipse(QPointF(r * 0.38, -r * 0.18), r * 0.78, r * 0.78)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(outer.subtracted(cut))
    elif name == "sun":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(0, 0), r * 0.48, r * 0.48)
        painter.setPen(pen)
        for i in range(8):
            ang = i * math.pi / 4.0
            painter.drawLine(
                QPointF(math.cos(ang) * r * 0.68, math.sin(ang) * r * 0.68),
                QPointF(math.cos(ang) * r * 1.0, math.sin(ang) * r * 1.0),
            )
    elif name == "fire":
        path = QPainterPath()
        path.moveTo(0, -r)
        path.cubicTo(r * 0.85, -r * 0.2, r * 0.9, r * 0.75, 0, r * 0.95)
        path.cubicTo(-r * 0.9, r * 0.75, -r * 0.85, -r * 0.2, 0, -r)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "bolt":
        path = QPainterPath()
        path.moveTo(r * 0.15, -r)
        path.lineTo(-r * 0.55, r * 0.08)
        path.lineTo(0.0, r * 0.08)
        path.lineTo(-r * 0.18, r)
        path.lineTo(r * 0.58, -r * 0.1)
        path.lineTo(0.02, -r * 0.1)
        path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "drop":
        path = QPainterPath()
        path.moveTo(0, -r)
        path.cubicTo(r * 0.8, 0, r * 0.85, r * 0.85, 0, r * 0.95)
        path.cubicTo(-r * 0.85, r * 0.85, -r * 0.8, 0, 0, -r)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "cloud":
        path = QPainterPath()
        path.addEllipse(QPointF(-r * 0.42, r * 0.15), r * 0.45, r * 0.4)
        path.addEllipse(QPointF(0, -r * 0.12), r * 0.52, r * 0.48)
        path.addEllipse(QPointF(r * 0.45, r * 0.18), r * 0.4, r * 0.36)
        path.addRoundedRect(QRectF(-r * 0.5, r * 0.1, r * 1.0, r * 0.45), r * 0.2, r * 0.2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "eye":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(-r, 0)
        path.quadTo(0, -r * 0.95, r, 0)
        path.quadTo(0, r * 0.95, -r, 0)
        painter.drawPath(path)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(0, 0), r * 0.32, r * 0.32)
    elif name == "music":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(-r * 0.3, r * 0.5), QPointF(-r * 0.3, -r * 0.65))
        painter.drawLine(QPointF(r * 0.45, r * 0.35), QPointF(r * 0.45, -r * 0.8))
        painter.drawLine(QPointF(-r * 0.3, -r * 0.65), QPointF(r * 0.45, -r * 0.8))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(-r * 0.48, r * 0.55), r * 0.26, r * 0.2)
        painter.drawEllipse(QPointF(r * 0.27, r * 0.4), r * 0.26, r * 0.2)
    elif name == "crown":
        path = QPainterPath()
        path.moveTo(-r * 0.85, r * 0.55)
        path.lineTo(-r * 0.95, -r * 0.35)
        path.lineTo(-r * 0.35, r * 0.08)
        path.lineTo(0, -r * 0.65)
        path.lineTo(r * 0.35, r * 0.08)
        path.lineTo(r * 0.95, -r * 0.35)
        path.lineTo(r * 0.85, r * 0.55)
        path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "clock":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(0, 0), r * 0.88, r * 0.88)
        painter.drawLine(QPointF(0, 0), QPointF(0, -r * 0.5))
        painter.drawLine(QPointF(0, 0), QPointF(r * 0.4, r * 0.15))
    elif name == "diamond":
        path = QPainterPath()
        path.moveTo(0, -r)
        path.lineTo(r * 0.78, 0)
        path.lineTo(0, r)
        path.lineTo(-r * 0.78, 0)
        path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "infinity":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(-r * 0.42, 0), r * 0.42, r * 0.36)
        painter.drawEllipse(QPointF(r * 0.42, 0), r * 0.42, r * 0.36)
    elif name == "home":
        path = QPainterPath()
        path.moveTo(0, -r * 0.9)
        path.lineTo(r * 0.9, -r * 0.05)
        path.lineTo(r * 0.65, -r * 0.05)
        path.lineTo(r * 0.65, r * 0.85)
        path.lineTo(-r * 0.65, r * 0.85)
        path.lineTo(-r * 0.65, -r * 0.05)
        path.lineTo(-r * 0.9, -r * 0.05)
        path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
    elif name == "key":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(-r * 0.42, 0), r * 0.38, r * 0.38)
        painter.drawLine(QPointF(-r * 0.04, 0), QPointF(r * 0.9, 0))
        painter.drawLine(QPointF(r * 0.55, 0), QPointF(r * 0.55, r * 0.35))
        painter.drawLine(QPointF(r * 0.82, 0), QPointF(r * 0.82, r * 0.28))
    elif name == "flower":
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(6):
            ang = i * math.pi / 3.0
            painter.drawEllipse(QPointF(math.cos(ang) * r * 0.45, math.sin(ang) * r * 0.45), r * 0.32, r * 0.32)
    else:
        # Clean monochrome Unicode symbol fallback for wing, skull, hand, car, phone
        glyphs = {
            "wing": "✦",
            "skull": "☠",
            "hand": "✋",
            "car": "➤",
            "phone": "☎",
        }
        glyph = glyphs.get(name, "✦")
        f = QFont("Sans", max(8, int(size * 0.85)))
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(QRectF(-size, -size, size * 2, size * 2), Qt.AlignmentFlag.AlignCenter, glyph)

    painter.restore()
