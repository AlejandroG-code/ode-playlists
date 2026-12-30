"""Candidate track generator combining Spotify Search, Artist Top Tracks, and pure curation."""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Callable, Sequence

from .blacklist import BlacklistStore
from .client import SpotifyClient
from .curator import CurationResult, FilterConfig, curate_tracks
from .models import SpotifyTrack
from .operations import set_difference, set_intersection, set_union, smart_interleave

_RANDOM_FALLBACK_QUERIES: tuple[str, ...] = (
    "indie chill",
    "late night r&b",
    "alternative electronic",
    "dream pop",
    "neo soul",
    "lo-fi beats",
    "synthwave",
    "ambient acoustic",
    "funk groove",
    "alt rock",
)


@dataclass(slots=True, frozen=True)
class SeedRequest:
    queries: tuple[str, ...] = field(default_factory=tuple)
    artist_names: tuple[str, ...] = field(default_factory=tuple)
    mood_tags: tuple[str, ...] = field(default_factory=tuple)
    excluded_playlist_ids: tuple[str, ...] = field(default_factory=tuple)
    dismissed_ids: tuple[str, ...] = field(default_factory=tuple)
    filter_config: FilterConfig = field(default_factory=FilterConfig)


@dataclass(slots=True)
class ProposalBundle:
    curation: CurationResult
    reserve_tracks: list[SpotifyTrack]


def parse_csv_tokens(raw: str) -> tuple[str, ...]:
    """Split comma/newline-separated user input into clean non-empty tokens."""
    parts = raw.replace("\n", ",").split(",")
    return tuple(p.strip() for p in parts if p.strip())


def generate_playlist_proposal(
    client: SpotifyClient,
    request: SeedRequest,
    on_progress: Callable[[str], None] | None = None,
) -> ProposalBundle:
    """Gather candidate tracks from seeds, apply exclusions/filters, and keep a reserve pool."""

    def _emit(msg: str) -> None:
        if on_progress is not None:
            on_progress(msg)

    # 1. Load tracks from exclusion playlists (anti-cloning).
    excluded_tracks: list[SpotifyTrack] = []
    for idx, pl_id in enumerate(request.excluded_playlist_ids, start=1):
        _emit(f"Leyendo playlist de exclusión {idx}/{len(request.excluded_playlist_ids)}...")
        excluded_tracks.extend(client.get_playlist_tracks(pl_id))

    # 2. Resolve seeds (if empty, activate automatic Random Discovery mode).
    queries = list(request.queries)
    artist_names = list(request.artist_names)
    mood_tags = list(request.mood_tags)
    random_mode = not (queries or artist_names or mood_tags)

    if random_mode:
        _emit("Modo random: eligiendo seeds automáticamente...")
        known_artists = list(
            {
                artist
                for t in excluded_tracks
                for artist in t.artists
                if artist and artist != "Unknown Artist"
            }
        )
        if known_artists:
            artist_names = random.sample(known_artists, k=min(5, len(known_artists)))
        mood_tags = random.sample(_RANDOM_FALLBACK_QUERIES, k=3)

    # 3. Gather candidate tracks from seeds.
    candidates: list[SpotifyTrack] = []
    per_query_limit = max(30, min(1500, request.filter_config.target_count))

    for artist in artist_names:
        _emit(f"Buscando artista: {artist}...")
        candidates.extend(client.search_tracks(artist, limit=per_query_limit))

    for query in queries:
        _emit(f"Buscando canciones: {query}...")
        candidates.extend(client.search_tracks(query, limit=per_query_limit))

    for tag in mood_tags:
        _emit(f"Explorando mood/género: {tag}...")
        candidates.extend(client.search_tracks(tag, limit=per_query_limit))

    if random_mode:
        random.shuffle(candidates)

    # 3. Curate with a generous limit first to keep a reserve pool for instant replacements.
    _emit("Deduplicando y aplicando filtros...")
    blacklist = BlacklistStore()
    candidates, _bl_removed = blacklist.filter_tracks(candidates)
    target = max(1, request.filter_config.target_count)
    expanded_cfg = FilterConfig(
        target_count=target * 3,
        explicit_mode=request.filter_config.explicit_mode,
        min_popularity=request.filter_config.min_popularity,
        max_popularity=request.filter_config.max_popularity,
        min_duration_ms=request.filter_config.min_duration_ms,
        max_duration_ms=request.filter_config.max_duration_ms,
    )
    full_curation = curate_tracks(
        candidates,
        excluded_tracks=excluded_tracks,
        dismissed_ids=request.dismissed_ids,
        config=expanded_cfg,
    )

    primary = full_curation.tracks[:target]
    reserve = full_curation.tracks[target:]
    curation = CurationResult(
        tracks=primary,
        removed_duplicates=full_curation.removed_duplicates,
        removed_excluded=full_curation.removed_excluded,
        removed_dismissed=full_curation.removed_dismissed,
        removed_by_filters=full_curation.removed_by_filters,
    )
    return ProposalBundle(curation=curation, reserve_tracks=reserve)


def combine_playlists(
    client: SpotifyClient,
    source_playlist_ids: Sequence[str],
    *,
    excluded_playlist_ids: Sequence[str] = (),
    dismissed_ids: Sequence[str] = (),
    filter_config: FilterConfig | None = None,
    operation: str = "union",  # "union" | "intersection" | "difference"
    shuffle: bool = False,
    interleave: bool = False,
    on_progress: Callable[[str], None] | None = None,
) -> ProposalBundle:
    """Combine playlists using set algebra (union/intersection/difference), blacklist, and filters."""

    def _emit(msg: str) -> None:
        if on_progress is not None:
            on_progress(msg)

    if not source_playlist_ids:
        raise ValueError("Marca al menos una playlist para combinar.")

    groups: list[list[SpotifyTrack]] = []
    for idx, pl_id in enumerate(source_playlist_ids, start=1):
        _emit(f"Leyendo playlist {idx}/{len(source_playlist_ids)}...")
        groups.append(client.get_playlist_tracks(pl_id, max_items=2000))

    source_set = set(source_playlist_ids)
    effective_excluded = [pid for pid in excluded_playlist_ids if pid not in source_set]

    excluded_tracks: list[SpotifyTrack] = []
    for idx, pl_id in enumerate(effective_excluded, start=1):
        _emit(f"Leyendo playlist de exclusión {idx}/{len(effective_excluded)}...")
        excluded_tracks.extend(client.get_playlist_tracks(pl_id, max_items=2000))

    if operation == "intersection":
        candidates = set_intersection(groups)
    elif operation == "difference":
        candidates = set_difference(groups[0], groups[1:] + ([excluded_tracks] if excluded_tracks else []))
        excluded_tracks = []
    else:
        candidates = set_union(groups)

    blacklist = BlacklistStore()
    candidates, _bl_removed = blacklist.filter_tracks(candidates)

    if shuffle:
        random.shuffle(candidates)
    elif interleave:
        candidates = smart_interleave(candidates)

    _emit("Deduplicando y aplicando filtros...")
    cfg = filter_config or FilterConfig(target_count=len(candidates) or 500)
    target = max(1, cfg.target_count)
    expanded_cfg = FilterConfig(
        target_count=max(target * 2, len(candidates)),
        explicit_mode=cfg.explicit_mode,
        min_popularity=cfg.min_popularity,
        max_popularity=cfg.max_popularity,
        min_duration_ms=cfg.min_duration_ms,
        max_duration_ms=cfg.max_duration_ms,
    )
    full_curation = curate_tracks(
        candidates,
        excluded_tracks=excluded_tracks,
        dismissed_ids=dismissed_ids,
        config=expanded_cfg,
    )
    primary = full_curation.tracks[:target]
    reserve = full_curation.tracks[target:]
    curation = CurationResult(
        tracks=primary,
        removed_duplicates=full_curation.removed_duplicates,
        removed_excluded=full_curation.removed_excluded,
        removed_dismissed=full_curation.removed_dismissed,
        removed_by_filters=full_curation.removed_by_filters,
    )
    return ProposalBundle(curation=curation, reserve_tracks=reserve)
