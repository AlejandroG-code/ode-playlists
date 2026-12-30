"""Playlist library indexer and natural-language Q&A engine for Ode."""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .models import SpotifyTrack


def normalize_text(text: str) -> str:
    """Lowercase and strip accents/diacritics for fuzzy Spanish/English matching."""
    decomposed = unicodedata.normalize("NFD", text.strip().lower())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


@dataclass(slots=True, frozen=True)
class IndexedPlaylist:
    id: str
    name: str
    tracks: tuple[SpotifyTrack, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "tracks": [
                {
                    "id": t.id,
                    "uri": t.uri,
                    "name": t.name,
                    "artists": list(t.artists),
                    "album": t.album,
                    "duration_ms": t.duration_ms,
                    "explicit": t.explicit,
                    "popularity": t.popularity,
                    "isrc": t.isrc,
                }
                for t in self.tracks
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IndexedPlaylist:
        tracks: list[SpotifyTrack] = []
        for raw in data.get("tracks") or []:
            if not isinstance(raw, dict):
                continue
            tid = str(raw.get("id") or "").strip()
            name = str(raw.get("name") or "").strip()
            if not tid or not name:
                continue
            tracks.append(
                SpotifyTrack(
                    id=tid,
                    uri=str(raw.get("uri") or f"spotify:track:{tid}"),
                    name=name,
                    artists=tuple(str(a) for a in (raw.get("artists") or []) if str(a).strip()),
                    album=str(raw.get("album") or ""),
                    duration_ms=int(raw.get("duration_ms") or 0),
                    explicit=bool(raw.get("explicit", False)),
                    popularity=int(raw.get("popularity") or 0),
                    isrc=str(raw.get("isrc") or ""),
                )
            )
        return cls(
            id=str(data.get("id") or ""),
            name=str(data.get("name") or "Untitled"),
            tracks=tuple(tracks),
        )


@dataclass(slots=True, frozen=True)
class IndexedTrackMatch:
    track: SpotifyTrack
    playlists: tuple[str, ...]


@dataclass(slots=True, frozen=True)
class ArtistCount:
    artist: str
    track_count: int
    playlists: tuple[str, ...]


@dataclass(slots=True)
class LibraryQueryResult:
    summary: str
    matches: list[IndexedTrackMatch] = field(default_factory=list)
    artists: list[ArtistCount] = field(default_factory=list)
    playlists: list[tuple[str, int]] = field(default_factory=list)

    def copyable_text(self) -> str:
        if self.matches:
            lines = []
            for m in self.matches:
                pl = f" [{', '.join(m.playlists)}]" if m.playlists else ""
                lines.append(f"{m.track.name} — {m.track.artists_display}{pl}")
            return "\n".join(lines)
        if self.artists:
            return "\n".join(f"{a.artist} ({a.track_count})" for a in self.artists)
        if self.playlists:
            return "\n".join(f"{name} ({count} canciones)" for name, count in self.playlists)
        return self.summary


DEFAULT_INDEX_PATH = Path.home() / ".config" / "ode" / "library_index.json"


class LibraryIndex:
    """Holds all indexed playlists and tracks, with optional JSON cache on disk."""

    def __init__(self, playlists: list[IndexedPlaylist] | None = None) -> None:
        self.playlists: list[IndexedPlaylist] = list(playlists or [])

    @property
    def total_tracks(self) -> int:
        return sum(len(pl.tracks) for pl in self.playlists)

    @property
    def unique_artist_count(self) -> int:
        seen: set[str] = set()
        for pl in self.playlists:
            for t in pl.tracks:
                for a in t.artists:
                    na = normalize_text(a)
                    if na:
                        seen.add(na)
        return len(seen)

    @property
    def top_artist(self) -> str | None:
        counts: dict[str, tuple[str, int]] = {}
        for pl in self.playlists:
            for t in pl.tracks:
                for a in t.artists:
                    na = normalize_text(a)
                    if not na:
                        continue
                    prev_name, prev_count = counts.get(na, (a, 0))
                    counts[na] = (prev_name, prev_count + 1)
        if not counts:
            return None
        return max(counts.values(), key=lambda x: x[1])[0]

    def save(self, path: Path = DEFAULT_INDEX_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"playlists": [pl.to_dict() for pl in self.playlists]}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = DEFAULT_INDEX_PATH) -> LibraryIndex:
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            raw_playlists = data.get("playlists") or []
            return cls([IndexedPlaylist.from_dict(p) for p in raw_playlists if isinstance(p, dict)])
        except Exception:
            return cls()

    @classmethod
    def fetch_from_client(
        cls,
        client: Any,
        progress_cb: Callable[[int, int, str], None] | None = None,
    ) -> LibraryIndex:
        """Read all user playlists and their tracks via `SpotifyClient`."""
        user_playlists = client.get_user_playlists(max_items=200)
        indexed: list[IndexedPlaylist] = []
        total = len(user_playlists)
        for i, pl in enumerate(user_playlists, start=1):
            if progress_cb is not None:
                progress_cb(i, total, pl.name)
            try:
                tracks = client.get_playlist_tracks(pl.id, max_items=1000)
            except Exception:
                tracks = []
            indexed.append(IndexedPlaylist(id=pl.id, name=pl.name, tracks=tuple(tracks)))
        return cls(indexed)


_PLAYLIST_TRIGGERS = (
    "que playlists",
    "cuales playlists",
    "mis playlists",
    "lista de playlists",
    "todas mis playlists",
    "what playlists",
    "my playlists",
    "list playlists",
)

_ARTIST_TRIGGERS = (
    "que artistas",
    "cuales artistas",
    "mis artistas",
    "lista de artistas",
    "todos los artistas",
    "what artists",
    "my artists",
    "list artists",
    "all artists",
)

_PLAYLIST_SCOPE_PATTERNS = (
    "en la playlist ",
    "en mi playlist ",
    "de la playlist ",
    "en playlist ",
    "in the playlist ",
    "in my playlist ",
    "from playlist ",
    "in playlist ",
)

_LEAD_INS = (
    "dame todas las canciones que tenga de ",
    "dame todas las canciones que tengo de ",
    "dame las canciones que tenga de ",
    "dame las canciones que tengo de ",
    "dame todas las canciones de ",
    "dame las canciones de ",
    "dame canciones de ",
    "muestrame todas las canciones de ",
    "muestrame las canciones de ",
    "muestrame canciones de ",
    "que canciones tengo de ",
    "que canciones tenga de ",
    "que canciones hay de ",
    "cuales canciones tengo de ",
    "cuantas canciones tengo de ",
    "cuantas canciones tenga de ",
    "cuantas canciones hay de ",
    "todas las canciones de ",
    "las canciones de ",
    "canciones de ",
    "cancion de ",
    "buscar canciones de ",
    "busca canciones de ",
    "buscar ",
    "busca ",
    "give me all the songs i have by ",
    "give me all songs i have by ",
    "give me all songs by ",
    "give me songs by ",
    "show me all songs by ",
    "show me songs by ",
    "what songs do i have by ",
    "how many songs do i have by ",
    "all songs by ",
    "songs by ",
    "songs from ",
    "tracks by ",
    "search ",
    "find ",
)

_SUFFIXES = (" porfa", " por favor", " please", " pls")
_STRIP_CHARS = " \t\n\r?¿!¡.\"'`"


def extract_subject(query: str) -> str:
    """Strip conversational Spanish/English filler phrases to isolate the target artist/song."""
    text = query.strip(_STRIP_CHARS)
    norm = normalize_text(text)

    for prefix in _LEAD_INS:
        if norm.startswith(prefix):
            text = text[len(prefix):]
            break

    norm_text = normalize_text(text)
    for suffix in _SUFFIXES:
        if norm_text.endswith(suffix):
            text = text[: -len(suffix)]
            norm_text = normalize_text(text)

    return text.strip(_STRIP_CHARS)


def _extract_playlist_scope(
    norm_query: str,
    original: str,
    playlists: list[IndexedPlaylist],
) -> tuple[list[IndexedPlaylist] | None, str | None, str]:
    for pattern in _PLAYLIST_SCOPE_PATTERNS:
        idx = norm_query.find(pattern)
        if idx == -1:
            continue
        after = norm_query[idx + len(pattern):].strip(_STRIP_CHARS)
        if not after:
            continue
        for pl in playlists:
            pl_norm = normalize_text(pl.name)
            if after in pl_norm or pl_norm in after:
                cleaned = original[:idx].strip()
                return [pl], pl.name, cleaned
    return None, None, original


def _deduplicate(entries: list[tuple[SpotifyTrack, str]]) -> list[IndexedTrackMatch]:
    by_key: dict[str, tuple[SpotifyTrack, list[str]]] = {}
    order: list[str] = []
    for track, pl_name in entries:
        key = track.id or f"{normalize_text(track.artists_display)}|{normalize_text(track.name)}"
        if key in by_key:
            existing_track, pls = by_key[key]
            if pl_name not in pls:
                pls.append(pl_name)
            by_key[key] = (existing_track, pls)
        else:
            order.append(key)
            by_key[key] = (track, [pl_name])
    return [IndexedTrackMatch(track=by_key[k][0], playlists=tuple(by_key[k][1])) for k in order]


def _summarize_artists(playlists: list[IndexedPlaylist]) -> list[ArtistCount]:
    data: dict[str, tuple[str, set[str], set[str]]] = {}
    for pl in playlists:
        for track in pl.tracks:
            for artist in track.artists:
                clean = artist.strip()
                if not clean:
                    continue
                key = normalize_text(clean)
                display, songs, pls = data.get(key, (clean, set(), set()))
                songs.add(track.id or normalize_text(track.name))
                pls.add(pl.name)
                data[key] = (display, songs, pls)
    result = [
        ArtistCount(artist=display, track_count=len(songs), playlists=tuple(sorted(pls)))
        for display, songs, pls in data.values()
    ]
    result.sort(key=lambda a: (-a.track_count, a.artist.lower()))
    return result


def query_library(raw_query: str, index: LibraryIndex) -> LibraryQueryResult:
    """Answer a natural-language question over the indexed playlists."""
    query = raw_query.strip()
    if not query:
        return LibraryQueryResult(
            summary='Escribe una pregunta, por ejemplo: "Dame todas las canciones que tenga de Billie Eilish".'
        )
    if not index.playlists:
        return LibraryQueryResult(
            summary='Todavía no se han leído tus playlists. Pulsa "Leer mis playlists" para indexar tu biblioteca de Spotify.'
        )

    norm = normalize_text(query)

    # 1. Listing playlists
    if any(t in norm for t in _PLAYLIST_TRIGGERS):
        ranked = sorted(((pl.name, len(pl.tracks)) for pl in index.playlists), key=lambda x: -x[1])
        return LibraryQueryResult(
            summary=f"Tienes {len(ranked)} playlist{'s' if len(ranked) != 1 else ''} con {index.total_tracks} canciones en total:",
            playlists=ranked,
        )

    # 2. Optional playlist scope ("en la playlist X")
    scoped_pls, matched_pl_name, cleaned_query = _extract_playlist_scope(norm, query, index.playlists)
    pool_pls = scoped_pls if scoped_pls is not None else index.playlists
    clean_norm = normalize_text(cleaned_query)

    # 3. Listing artists
    if any(t in clean_norm for t in _ARTIST_TRIGGERS):
        artists = _summarize_artists(pool_pls)
        scope_text = f' en "{matched_pl_name}"' if matched_pl_name else ""
        return LibraryQueryResult(
            summary=f"Encontré {len(artists)} artista{'s' if len(artists) != 1 else ''}{scope_text}:",
            artists=artists,
        )

    # 4. Subject extraction
    subject = extract_subject(cleaned_query)
    norm_subject = normalize_text(subject)
    is_count = any(w in clean_norm for w in ("cuantas", "cuantos", "how many"))

    all_entries = [(track, pl.name) for pl in pool_pls for track in pl.tracks]

    if not norm_subject and matched_pl_name:
        matches = _deduplicate(all_entries)
        return LibraryQueryResult(
            summary=f'La playlist "{matched_pl_name}" tiene {len(matches)} canción{"es" if len(matches) != 1 else ""}:',
            matches=matches,
        )

    if not norm_subject:
        matches = _deduplicate(all_entries)
        return LibraryQueryResult(
            summary=f"Tienes {len(matches)} canciones únicas en {len(index.playlists)} playlists.",
            matches=matches[:50],
        )

    # 5. Match by artist first, then fall back to song title / album / playlist name
    artist_entries = [
        (t, pl_name)
        for t, pl_name in all_entries
        if any(norm_subject in normalize_text(a) for a in t.artists)
    ]

    if artist_entries:
        matched_entries = artist_entries
        match_kind = f"de {subject}"
    else:
        matched_entries = [
            (t, pl_name)
            for t, pl_name in all_entries
            if norm_subject in normalize_text(t.name)
            or norm_subject in normalize_text(t.album)
            or norm_subject in normalize_text(pl_name)
        ]
        match_kind = f'que coinciden con "{subject}"'

    matches = _deduplicate(matched_entries)
    scope_text = f' en "{matched_pl_name}"' if matched_pl_name else ""

    if not matches:
        return LibraryQueryResult(summary=f"No encontré canciones {match_kind}{scope_text}.")

    verb = "Tienes" if is_count else "Encontré"
    plural = "" if len(matches) == 1 else "es"
    return LibraryQueryResult(
        summary=f"{verb} {len(matches)} canción{plural} {match_kind}{scope_text}:",
        matches=matches,
    )
