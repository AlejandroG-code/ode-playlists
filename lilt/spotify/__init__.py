"""Spotify Playlist Studio backend package for Ode."""

from .auth import DEFAULT_SCOPES, SpotifyAuth, generate_pkce_pair, list_profiles, session_path_for_profile
from .blacklist import BlacklistStore
from .client import SpotifyClient
from .cover import COVER_TEMPLATES, generate_playlist_cover_jpeg
from .io_formats import export_tracks_to_file, import_tracks_from_file
from .presets import PresetStore, SmartPreset, run_preset_headless
from .resolver import parse_freeform_lines, resolve_freeform_tracks
from .operations import (
    PlaylistDiff,
    compute_playlist_diff,
    discover_deep_cuts,
    find_new_releases,
    precache_lyrics_for_tracks,
    set_difference,
    set_intersection,
    set_union,
    smart_interleave,
)
from .curator import (
    CurationResult,
    ExplicitMode,
    FilterConfig,
    apply_filters,
    curate_tracks,
    deduplicate_tracks,
    normalize_track_id,
    normalize_track_uri,
    subtract_tracks,
)
from .generator import (
    ProposalBundle,
    SeedRequest,
    combine_playlists,
    generate_playlist_proposal,
    parse_csv_tokens,
)
from .models import (
    ExportReport,
    SpotifyApiError,
    SpotifyAuthError,
    SpotifyError,
    SpotifyPlaylist,
    SpotifyRateLimitError,
    SpotifyToken,
    SpotifyTrack,
    SpotifyUser,
)

__all__ = [
    "CurationResult",
    "DEFAULT_SCOPES",
    "ExplicitMode",
    "ExportReport",
    "FilterConfig",
    "ProposalBundle",
    "SeedRequest",
    "SpotifyApiError",
    "SpotifyAuth",
    "SpotifyAuthError",
    "SpotifyClient",
    "SpotifyError",
    "SpotifyPlaylist",
    "SpotifyRateLimitError",
    "SpotifyToken",
    "SpotifyTrack",
    "SpotifyUser",
    "apply_filters",
    "combine_playlists",
    "curate_tracks",
    "deduplicate_tracks",
    "generate_pkce_pair",
    "generate_playlist_proposal",
    "normalize_track_id",
    "normalize_track_uri",
    "parse_csv_tokens",
    "subtract_tracks",
]
