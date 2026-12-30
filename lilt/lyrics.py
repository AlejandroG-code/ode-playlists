"""Lyrics data types, LRC/TTML parsers, LRCLIB & Cider Apple Music fetchers."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
import xml.sax
import xml.sax.handler
from dataclasses import dataclass
from typing import Any

from .theme import AlbumPalette


@dataclass
class Word:
    text: str
    start: float  # seconds
    end: float


@dataclass
class LyricLine:
    start: float
    end: float
    words: list[Word]


@dataclass
class Lyrics:
    lines: list[LyricLine]
    word_timed: bool  # False means word times were estimated from line times


def parse_time(text: str | None) -> float | None:
    """Turns '0.080', '13.141', '2:27.610', '00:00:10.050' or '12.3s' into seconds."""
    if not text:
        return None
    s = text.strip()
    if not s:
        return None
    if s.endswith("s"):
        s = s[:-1]
    seconds = 0.0
    for part in s.split(":"):
        try:
            value = float(part)
        except ValueError:
            return None
        seconds = seconds * 60.0 + value
    return seconds


def estimate_words(text: str, start: float, end: float) -> list[Word]:
    """Spreads a line's time over its words, longer words getting more time."""
    pieces = text.split()
    total_letters = sum(len(p) for p in pieces)
    if total_letters == 0:
        return []
    words: list[Word] = []
    t = start
    span = max(end - start, 0.01)
    for piece in pieces:
        share = span * len(piece) / total_letters
        words.append(Word(text=piece, start=t, end=t + share))
        t += share
    return words


def unescape_html(text: str) -> str:
    """Cider HTML-escapes every string it proxies, tags included. Undo that once."""
    if text.startswith("<"):
        return text
    result = text
    result = result.replace("&lt;", "<")
    result = result.replace("&gt;", ">")
    result = result.replace("&quot;", '"')
    result = result.replace("&#39;", "'")
    result = result.replace("&#x27;", "'")
    # Last, so "&amp;amp;" becomes "&amp;", which is still valid XML.
    result = result.replace("&amp;", "&")
    return result


def find_string(key: str, value: Any) -> str | None:
    """Looks through nested JSON for the first string stored under `key`."""
    if isinstance(value, dict):
        if isinstance(value.get(key), str):
            return value[key]
        for child in value.values():
            found = find_string(key, child)
            if found is not None:
                return found
    elif isinstance(value, list):
        for child in value:
            found = find_string(key, child)
            if found is not None:
                return found
    return None


def parse_lrc(text: str) -> Lyrics:
    """Reads LRC lyrics: '[01:02.50]words' per line, plus Enhanced LRC '<01:02.80>' word tags."""
    stamped: list[tuple[float, str]] = []
    for raw in text.splitlines():
        rest = raw
        times: list[float] = []
        while rest.startswith("["):
            close = rest.find("]")
            if close == -1:
                break
            parsed = parse_time(rest[1:close])
            if parsed is not None:
                times.append(parsed)
            rest = rest[close + 1 :]
        content = rest.strip()
        for t in times:
            stamped.append((t, content))

    stamped.sort(key=lambda item: item[0])

    lines: list[LyricLine] = []
    word_timed = False
    for i, (start, content) in enumerate(stamped):
        end = stamped[i + 1][0] if i + 1 < len(stamped) else start + 4.0
        if not content:
            continue  # empty line marks an instrumental gap

        words: list[Word] = []
        if "<" in content:
            for piece in content.split("<")[1:]:
                close = piece.find(">")
                if close == -1:
                    continue
                t = parse_time(piece[:close])
                if t is None:
                    continue
                w = piece[close + 1 :].strip()
                if w:
                    words.append(Word(text=w, start=t, end=t))
            for k in range(len(words)):
                words[k].end = words[k + 1].start if k + 1 < len(words) else end
            if words:
                word_timed = True

        if not words:
            words = estimate_words(content, start=start, end=min(end, start + 8.0))
        lines.append(LyricLine(start=start, end=end, words=words))

    return Lyrics(lines=lines, word_timed=word_timed)


class _TTMLHandler(xml.sax.handler.ContentHandler):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[LyricLine] = []
        self.saw_timed_words = False
        self._in_line = False
        self._line_start = 0.0
        self._line_end = 0.0
        self._line_words: list[Word] = []
        self._line_text = ""
        self._word_start: float | None = None
        self._word_end = 0.0
        self._word_text = ""
        self._space_before_next_word = True

    def startElement(self, name: str, attrs) -> None:
        local = name.split(":")[-1]
        if local == "p":
            self._in_line = True
            self._line_start = parse_time(attrs.get("begin")) or 0.0
            self._line_end = parse_time(attrs.get("end")) or (self._line_start + 3.0)
            self._line_words = []
            self._line_text = ""
            self._space_before_next_word = True
        elif local == "span" and self._in_line:
            begin = parse_time(attrs.get("begin"))
            if begin is not None:
                self._word_start = begin
                self._word_end = parse_time(attrs.get("end")) or (begin + 0.3)
                self._word_text = ""

    def characters(self, content: str) -> None:
        if not self._in_line:
            return
        if self._word_start is not None:
            self._word_text += content
        else:
            self._line_text += content
            if any(ch.isspace() for ch in content):
                self._space_before_next_word = True

    def endElement(self, name: str) -> None:
        local = name.split(":")[-1]
        if local == "span" and self._word_start is not None:
            self._finish_word(self._word_start)
            self._word_start = None
        elif local == "p" and self._in_line:
            if not self._line_words:
                self._line_words = estimate_words(self._line_text, self._line_start, self._line_end)
            else:
                self.saw_timed_words = True
            if self._line_words:
                self.lines.append(
                    LyricLine(start=self._line_start, end=self._line_end, words=self._line_words)
                )
            self._in_line = False

    def _finish_word(self, start: float) -> None:
        trimmed = self._word_text.strip()
        starts_with_space = bool(self._word_text) and self._word_text[0].isspace()
        ends_with_space = bool(self._word_text) and self._word_text[-1].isspace()
        if not trimmed:
            return
        if not self._space_before_next_word and not starts_with_space and self._line_words:
            self._line_words[-1].text += trimmed
            self._line_words[-1].end = self._word_end
        else:
            self._line_words.append(Word(text=trimmed, start=start, end=self._word_end))
        self._space_before_next_word = ends_with_space


def parse_ttml(ttml: str) -> Lyrics:
    handler = _TTMLHandler()
    try:
        xml.sax.parseString(ttml.encode("utf-8"), handler)
    except Exception:
        pass
    return Lyrics(lines=handler.lines, word_timed=handler.saw_timed_words)


class LyricsStore:
    """Fetches lyrics (Apple TTML via Cider when configured, else LRCLIB) and album art palettes."""

    def __init__(self, cider) -> None:
        self._cider = cider
        self._apple_cache: dict[str, Lyrics] = {}
        self._lrclib_cache: dict[str, Lyrics] = {}
        self._catalog_ids: dict[str, str | None] = {}
        self._storefront: str | None = None

    def lyrics(self, track) -> Lyrics | None:
        apple = self._apple_lyrics(track)
        if apple is not None:
            return apple
        return self._lrclib_lyrics(track)

    def palette_for(self, track) -> AlbumPalette | None:
        hexes = self._cider_artwork_colors(track)
        if hexes:
            pal = AlbumPalette.from_hexes(hexes)
            if pal is not None:
                return pal
        if getattr(track, "art_url", None):
            return AlbumPalette.from_art_url(track.art_url)
        return None

    def apple_music_reachable(self) -> bool:
        if not self._cider.token:
            return False
        return self._cider.amapi("/v1/me/storefront") is not None

    def _storefront_id(self) -> str:
        if self._storefront:
            return self._storefront
        data = self._cider.amapi("/v1/me/storefront")
        try:
            sf = data["data"]["data"][0]["id"]
            if isinstance(sf, str) and sf:
                self._storefront = sf
                return sf
        except Exception:
            pass
        return "us"

    def _catalog_id(self, track, storefront: str) -> str | None:
        if track.catalog_id:
            return track.catalog_id
        key = f"{track.title}|{track.artist}"
        if key in self._catalog_ids:
            return self._catalog_ids[key]
        query = urllib.parse.urlencode(
            {"term": f"{track.title} {track.artist}", "types": "songs", "limit": "1"},
            quote_via=urllib.parse.quote,
        )
        data = self._cider.amapi(f"/v1/catalog/{storefront}/search?{query}")
        found: str | None = None
        try:
            found = data["data"]["results"]["songs"]["data"][0]["id"]
        except Exception:
            found = None
        self._catalog_ids[key] = found
        return found

    def _cider_artwork_colors(self, track) -> list[str]:
        if not self._cider.token:
            return []
        store = self._storefront_id()
        cid = self._catalog_id(track, store)
        if not cid:
            return []
        data = self._cider.amapi(f"/v1/catalog/{store}/songs/{cid}")
        try:
            artwork = data["data"]["data"][0]["attributes"]["artwork"]
            colors: list[str] = []
            for key in ("bgColor", "textColor1", "textColor2", "textColor3", "textColor4"):
                val = artwork.get(key)
                if isinstance(val, str):
                    colors.append(val)
            return colors
        except Exception:
            return []

    def _apple_lyrics(self, track) -> Lyrics | None:
        if not self.apple_music_reachable():
            return None
        store = self._storefront_id()
        cid = self._catalog_id(track, store)
        if not cid:
            return None
        if cid in self._apple_cache:
            return self._apple_cache[cid]
        for kind in ("syllable-lyrics", "lyrics"):
            data = self._cider.amapi(f"/v1/catalog/{store}/songs/{cid}/{kind}")
            if not data:
                continue
            ttml = find_string("ttml", data)
            if not ttml:
                continue
            parsed = parse_ttml(unescape_html(ttml))
            if parsed.lines:
                self._apple_cache[cid] = parsed
                return parsed
        return None

    def _lrclib_lyrics(self, track) -> Lyrics | None:
        key = f"{track.title}|{track.artist}"
        if key in self._lrclib_cache:
            return self._lrclib_cache[key]

        params: dict[str, str] = {
            "track_name": track.title,
            "artist_name": track.artist,
        }
        if track.album:
            params["album_name"] = track.album
        if track.duration is not None and track.duration > 0:
            params["duration"] = str(int(round(track.duration)))

        synced: str | None = None
        exact_url = "https://lrclib.net/api/get?" + urllib.parse.urlencode(params)
        data = self._fetch_json(exact_url)
        if isinstance(data, dict) and isinstance(data.get("syncedLyrics"), str) and data["syncedLyrics"].strip():
            synced = data["syncedLyrics"]

        if not synced:
            search_params = {"track_name": track.title, "artist_name": track.artist}
            search_url = "https://lrclib.net/api/search?" + urllib.parse.urlencode(search_params)
            synced = self._pick_synced(self._fetch_json(search_url))

        if not synced:
            # Strip Spotify/YouTube suffixes like "[From ...]", "(feat. ...)", "- Remastered"
            clean_title = re.sub(r"\s*[\[\(].*?[\]\)]", "", track.title)
            clean_title = re.sub(r"\s+-\s+.*$", "", clean_title).strip() or track.title
            q = f"{clean_title} {track.artist}".strip()
            fallback_url = "https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": q})
            synced = self._pick_synced(self._fetch_json(fallback_url))

        if not synced:
            return None
        parsed = parse_lrc(synced)
        if not parsed.lines:
            return None
        self._lrclib_cache[key] = parsed
        return parsed

    @staticmethod
    def _pick_synced(results: Any) -> str | None:
        if not isinstance(results, list):
            return None
        for item in results:
            if isinstance(item, dict):
                s = item.get("syncedLyrics")
                if isinstance(s, str) and s.strip():
                    return s
        return None

    @staticmethod
    def _fetch_json(url: str) -> Any:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Ode 1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status != 200:
                    return None
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None
