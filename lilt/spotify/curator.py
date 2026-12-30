"""Pure domain logic for track normalization, deduplication, exclusion, and filtering."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

from .models import SpotifyTrack

_SPOTIFY_TRACK_URL_RE = re.compile(r"open\.spotify\.com/(?:intl-[a-z]+/)?track/([A-Za-z0-9]+)")


class ExplicitMode(str, Enum):
    ANY = "any"
    EXCLUDE = "exclude"
    ALLOW_ONLY = "allow_only"


@dataclass(slots=True, frozen=True)
class FilterConfig:
    target_count: int = 30
    explicit_mode: ExplicitMode = ExplicitMode.ANY
    min_popularity: int = 0
    max_popularity: int = 100
    min_duration_ms: int | None = None
    max_duration_ms: int | None = None


@dataclass(slots=True, frozen=True)
class CurationResult:
    tracks: list[SpotifyTrack]
    removed_duplicates: int = 0
    removed_excluded: int = 0
    removed_dismissed: int = 0
    removed_by_filters: int = 0


def normalize_track_id(value: str) -> str:
    """Extract a canonical Spotify track ID from an ID, URI, or open.spotify.com URL."""
    raw = (value or "").strip()
    if not raw:
        return ""
    if raw.startswith("spotify:track:"):
        return raw.split(":")[-1].strip()
    match = _SPOTIFY_TRACK_URL_RE.search(raw)
    if match:
        return match.group(1).strip()
    if "?" in raw:
        raw = raw.split("?", 1)[0]
    return raw.strip()


def normalize_track_uri(value: str) -> str:
    """Return a canonical `spotify:track:<id>` URI or empty string."""
    track_id = normalize_track_id(value)
    return f"spotify:track:{track_id}" if track_id else ""


def track_identity_keys(track: SpotifyTrack) -> tuple[str, ...]:
    """Return canonical identity keys for deduplication (track ID + optional ISRC)."""
    keys: list[str] = []
    tid = normalize_track_id(track.id or track.uri)
    if tid:
        keys.append(f"id:{tid}")
    if track.isrc:
        keys.append(f"isrc:{track.isrc.strip().upper()}")
    return tuple(keys)


def deduplicate_tracks(tracks: Iterable[SpotifyTrack]) -> tuple[list[SpotifyTrack], int]:
    """Remove internal duplicates (matching ID/URI or ISRC) preserving first occurrence."""
    seen: set[str] = set()
    unique: list[SpotifyTrack] = []
    removed = 0

    for track in tracks:
        keys = track_identity_keys(track)
        if not keys:
            removed += 1
            continue
        if any(k in seen for k in keys):
            removed += 1
            continue
        seen.update(keys)
        unique.append(track)

    return unique, removed


def subtract_tracks(
    candidates: Iterable[SpotifyTrack],
    *,
    excluded_tracks: Iterable[SpotifyTrack] = (),
    excluded_ids: Iterable[str] = (),
) -> tuple[list[SpotifyTrack], int]:
    """Exclude any candidate present in excluded_tracks (by ID or ISRC) or excluded_ids."""
    blocked: set[str] = set()
    for track in excluded_tracks:
        blocked.update(track_identity_keys(track))
    for raw_id in excluded_ids:
        tid = normalize_track_id(raw_id)
        if tid:
            blocked.add(f"id:{tid}")

    kept: list[SpotifyTrack] = []
    removed = 0
    for track in candidates:
        keys = track_identity_keys(track)
        if any(k in blocked for k in keys):
            removed += 1
            continue
        kept.append(track)

    return kept, removed


def apply_filters(
    tracks: Iterable[SpotifyTrack],
    config: FilterConfig,
) -> tuple[list[SpotifyTrack], int]:
    """Apply explicit, popularity, duration, and target_count filters deterministically."""
    passed: list[SpotifyTrack] = []
    removed = 0

    for track in tracks:
        if config.explicit_mode == ExplicitMode.EXCLUDE and track.explicit:
            removed += 1
            continue
        if config.explicit_mode == ExplicitMode.ALLOW_ONLY and not track.explicit:
            removed += 1
            continue
        if track.popularity < config.min_popularity or track.popularity > config.max_popularity:
            removed += 1
            continue
        if config.min_duration_ms is not None and track.duration_ms < config.min_duration_ms:
            removed += 1
            continue
        if config.max_duration_ms is not None and track.duration_ms > config.max_duration_ms:
            removed += 1
            continue
        passed.append(track)

    limit = max(0, config.target_count)
    if limit and len(passed) > limit:
        passed = passed[:limit]

    return passed, removed


def curate_tracks(
    candidates: Iterable[SpotifyTrack],
    *,
    excluded_tracks: Iterable[SpotifyTrack] = (),
    excluded_ids: Iterable[str] = (),
    dismissed_ids: Iterable[str] = (),
    config: FilterConfig | None = None,
) -> CurationResult:
    """Run the full pure curation pipeline: deduplicate -> exclude -> dismiss -> filter."""
    deduped, removed_dups = deduplicate_tracks(candidates)
    after_excluded, removed_excl = subtract_tracks(
        deduped,
        excluded_tracks=excluded_tracks,
        excluded_ids=excluded_ids,
    )
    after_dismissed, removed_dism = subtract_tracks(
        after_excluded,
        excluded_ids=dismissed_ids,
    )
    final_tracks, removed_filt = apply_filters(
        after_dismissed,
        config or FilterConfig(),
    )
    return CurationResult(
        tracks=final_tracks,
        removed_duplicates=removed_dups,
        removed_excluded=removed_excl,
        removed_dismissed=removed_dism,
        removed_by_filters=removed_filt,
    )
