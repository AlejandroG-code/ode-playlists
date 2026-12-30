"""Advanced playlist operations: set algebra, diff/sync, smart interleave, deep cuts, release radar, lyrics precache."""

from __future__ import annotations

import datetime as _dt
import heapq
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

from ..config import config_dir
from .curator import deduplicate_tracks, track_identity_keys
from .models import SpotifyTrack


# ── #6 Set Algebra (Union, Intersection, Difference) ─────────────────────────


def set_union(groups: Sequence[Iterable[SpotifyTrack]]) -> list[SpotifyTrack]:
    """Return deduplicated union of all track groups preserving order."""
    combined: list[SpotifyTrack] = []
    for g in groups:
        combined.extend(g)
    unique, _ = deduplicate_tracks(combined)
    return unique


def set_intersection(groups: Sequence[Iterable[SpotifyTrack]]) -> list[SpotifyTrack]:
    """Return tracks present in EVERY group (matched by canonical ID or ISRC)."""
    if not groups:
        return []
    first_unique, _ = deduplicate_tracks(groups[0])
    if len(groups) == 1:
        return first_unique

    other_key_sets: list[set[str]] = []
    for g in groups[1:]:
        keys: set[str] = set()
        for t in g:
            keys.update(track_identity_keys(t))
        other_key_sets.append(keys)

    result: list[SpotifyTrack] = []
    for track in first_unique:
        t_keys = track_identity_keys(track)
        if all(any(k in ks for k in t_keys) for ks in other_key_sets):
            result.append(track)
    return result


def set_difference(
    primary: Iterable[SpotifyTrack],
    subtract_groups: Sequence[Iterable[SpotifyTrack]],
) -> list[SpotifyTrack]:
    """Return tracks in `primary` not present in any of `subtract_groups`."""
    blocked: set[str] = set()
    for g in subtract_groups:
        for t in g:
            blocked.update(track_identity_keys(t))
    unique_primary, _ = deduplicate_tracks(primary)
    return [t for t in unique_primary if not any(k in blocked for k in track_identity_keys(t))]


# ── #7 Diff & Sync ───────────────────────────────────────────────────────────


@dataclass(slots=True, frozen=True)
class PlaylistDiff:
    to_add: list[SpotifyTrack]
    to_remove: list[SpotifyTrack]
    unchanged: list[SpotifyTrack]


def compute_playlist_diff(
    desired: Sequence[SpotifyTrack],
    existing: Sequence[SpotifyTrack],
) -> PlaylistDiff:
    """Compute minimal diff between desired preview tracks and an existing Spotify playlist."""
    existing_keys: set[str] = set()
    for t in existing:
        existing_keys.update(track_identity_keys(t))

    desired_keys: set[str] = set()
    for t in desired:
        desired_keys.update(track_identity_keys(t))

    to_add: list[SpotifyTrack] = []
    unchanged: list[SpotifyTrack] = []
    for t in desired:
        if any(k in existing_keys for k in track_identity_keys(t)):
            unchanged.append(t)
        else:
            to_add.append(t)

    to_remove = [t for t in existing if not any(k in desired_keys for k in track_identity_keys(t))]
    return PlaylistDiff(to_add=to_add, to_remove=to_remove, unchanged=unchanged)


# ── #10 Smart Interleave (Anti-repetition ordering) ──────────────────────────


def smart_interleave(tracks: Sequence[SpotifyTrack]) -> list[SpotifyTrack]:
    """Reorder tracks to maximize spacing between consecutive tracks by the same artist."""
    if len(tracks) <= 2:
        return list(tracks)

    buckets: dict[str, list[SpotifyTrack]] = defaultdict(list)
    for t in tracks:
        key = (t.artists[0].strip().lower() if t.artists else t.id)
        buckets[key].append(t)

    # Max-heap of (-remaining_count, artist_key)
    heap: list[tuple[int, str]] = [(-len(items), key) for key, items in buckets.items()]
    heapq.heapify(heap)

    ordered: list[SpotifyTrack] = []
    prev_item: tuple[int, str] | None = None

    while heap:
        neg_count, key = heapq.heappop(heap)
        ordered.append(buckets[key].pop(0))
        if prev_item is not None and prev_item[0] < 0:
            heapq.heappush(heap, prev_item)
        new_neg = neg_count + 1
        prev_item = (new_neg, key) if new_neg < 0 else None

    if prev_item is not None:
        _, key = prev_item
        ordered.extend(buckets[key])

    return ordered


# ── #11 Deep Cuts & #12 Release Radar ────────────────────────────────────────


def discover_deep_cuts(
    client,
    artist_names: Sequence[str],
    *,
    max_albums_per_artist: int = 6,
    on_progress: Callable[[str], None] | None = None,
) -> list[SpotifyTrack]:
    """Traverse artists' albums/singles to pull full discography deep cuts."""
    tracks: list[SpotifyTrack] = []
    for artist in artist_names:
        if on_progress:
            on_progress(f"Explorando discografía de {artist}...")
        artist_ids = client.search_artist_ids(artist, limit=1)
        if not artist_ids:
            continue
        albums = client.get_artist_albums(artist_ids[0], limit=max_albums_per_artist)
        for alb in albums:
            alb_id = str(alb.get("id") or "")
            alb_name = str(alb.get("name") or "")
            if alb_id:
                tracks.extend(client.get_album_tracks(alb_id, album_name=alb_name))
    return tracks


def find_new_releases(
    client,
    artist_names: Sequence[str],
    *,
    days: int = 90,
    on_progress: Callable[[str], None] | None = None,
) -> list[SpotifyTrack]:
    """Find tracks from albums/singles released by artists within the last `days`."""
    cutoff = _dt.date.today() - _dt.timedelta(days=max(1, days))
    tracks: list[SpotifyTrack] = []

    for artist in artist_names:
        if on_progress:
            on_progress(f"Buscando lanzamientos recientes de {artist}...")
        artist_ids = client.search_artist_ids(artist, limit=1)
        if not artist_ids:
            continue
        albums = client.get_artist_albums(artist_ids[0], limit=10)
        for alb in albums:
            rel_str = str(alb.get("release_date") or "").strip()
            rel_date = _parse_spotify_date(rel_str)
            if rel_date is None or rel_date < cutoff:
                continue
            alb_id = str(alb.get("id") or "")
            alb_name = str(alb.get("name") or "")
            if alb_id:
                tracks.extend(client.get_album_tracks(alb_id, album_name=alb_name))
    return tracks


def _parse_spotify_date(raw: str) -> _dt.date | None:
    if not raw:
        return None
    parts = raw.split("-")
    try:
        year = int(parts[0])
        month = int(parts[1]) if len(parts) >= 2 else 1
        day = int(parts[2]) if len(parts) >= 3 else 1
        return _dt.date(year, month, day)
    except (ValueError, IndexError):
        return None


# ── #16 Lyrics Pre-cache (LRCLIB) ────────────────────────────────────────────


def precache_lyrics_for_tracks(
    tracks: Sequence[SpotifyTrack],
    *,
    cache_dir: Path | None = None,
    on_progress: Callable[[str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> tuple[int, int]:
    """Fetch and cache LRCLIB synced lyrics locally for a list of tracks. Returns (cached, missed)."""
    from ..lyrics import fetch_lrclib

    out_dir = cache_dir or (config_dir() / "lyrics_cache")
    out_dir.mkdir(parents=True, exist_ok=True)
    cached = 0
    missed = 0
    total = len(tracks)

    for idx, track in enumerate(tracks, start=1):
        if is_cancelled and is_cancelled():
            break
        if on_progress:
            on_progress(f"Pre-cacheando letras {idx}/{total}: {track.name}...")
        target = out_dir / f"{track.id}.json"
        if target.exists():
            cached += 1
            continue
        try:
            doc = fetch_lrclib(track.name, track.artists_display, track.duration_ms / 1000.0)
            if doc and doc.lines:
                payload = {
                    "id": track.id,
                    "title": track.name,
                    "artist": track.artists_display,
                    "lines": len(doc.lines),
                }
                target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                cached += 1
            else:
                missed += 1
        except Exception:
            missed += 1

    return cached, missed
