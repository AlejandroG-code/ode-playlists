"""Persistent global Never-Again blacklist (tracks and artists) for Ode."""

from __future__ import annotations

import json
from pathlib import Path

from ..config import config_dir
from .curator import normalize_track_id
from .models import SpotifyTrack


class BlacklistStore:
    """Stores permanently blocked track IDs and artist names in ~/.config/ode/spotify_blacklist.json."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or (config_dir() / "spotify_blacklist.json")
        self.track_ids: set[str] = set()
        self.artists: set[str] = set()
        self._load()

    def _load(self) -> None:
        try:
            if not self._path.exists():
                return
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self.track_ids = {
                    normalize_track_id(str(x))
                    for x in (raw.get("track_ids") or [])
                    if normalize_track_id(str(x))
                }
                self.artists = {
                    str(x).strip().lower()
                    for x in (raw.get("artists") or [])
                    if str(x).strip()
                }
        except Exception:
            pass

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        payload = {
            "track_ids": sorted(self.track_ids),
            "artists": sorted(self.artists),
        }
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self._path)

    def add_track(self, track_id_or_uri: str) -> None:
        tid = normalize_track_id(track_id_or_uri)
        if tid:
            self.track_ids.add(tid)
            self.save()

    def add_artist(self, artist_name: str) -> None:
        clean = artist_name.strip().lower()
        if clean:
            self.artists.add(clean)
            self.save()

    def remove_track(self, track_id_or_uri: str) -> None:
        tid = normalize_track_id(track_id_or_uri)
        if tid in self.track_ids:
            self.track_ids.discard(tid)
            self.save()

    def clear(self) -> None:
        self.track_ids.clear()
        self.artists.clear()
        self.save()

    def is_blocked(self, track: SpotifyTrack) -> bool:
        tid = normalize_track_id(track.id or track.uri)
        if tid and tid in self.track_ids:
            return True
        for artist in track.artists:
            if artist.strip().lower() in self.artists:
                return True
        return False

    def filter_tracks(self, tracks: list[SpotifyTrack]) -> tuple[list[SpotifyTrack], int]:
        kept: list[SpotifyTrack] = []
        removed = 0
        for t in tracks:
            if self.is_blocked(t):
                removed += 1
            else:
                kept.append(t)
        return kept, removed
