"""Typed domain models and error hierarchy for Ode's Spotify integration."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


class SpotifyError(Exception):
    """Base error for Spotify authentication and API operations."""


class SpotifyAuthError(SpotifyError):
    """Raised when OAuth login, token refresh, or credentials fail."""


class SpotifyApiError(SpotifyError):
    """Raised when Spotify Web API returns an HTTP error."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(f"Spotify API HTTP {status_code}: {message}")


class SpotifyRateLimitError(SpotifyApiError):
    """Raised when Spotify returns HTTP 429 Too Many Requests."""

    def __init__(self, retry_after: float, message: str = "Rate limit exceeded") -> None:
        self.retry_after = retry_after
        super().__init__(429, f"{message} (retry after {retry_after:.1f}s)")


@dataclass(slots=True)
class SpotifyToken:
    access_token: str
    refresh_token: str
    expires_at: float
    scope: str = ""
    token_type: str = "Bearer"

    def is_expired(self, leeway_seconds: float = 60.0) -> bool:
        return time.time() >= (self.expires_at - leeway_seconds)

    def to_dict(self) -> dict[str, Any]:
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at,
            "scope": self.scope,
            "token_type": self.token_type,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SpotifyToken:
        return cls(
            access_token=str(data.get("access_token", "")),
            refresh_token=str(data.get("refresh_token", "")),
            expires_at=float(data.get("expires_at", 0.0)),
            scope=str(data.get("scope", "")),
            token_type=str(data.get("token_type", "Bearer")),
        )


@dataclass(slots=True, frozen=True)
class SpotifyUser:
    id: str
    display_name: str
    country: str = ""
    product: str = ""
    image_url: str = ""

    @classmethod
    def from_api(cls, payload: dict[str, Any]) -> SpotifyUser:
        images = payload.get("images") or []
        image_url = str(images[0].get("url", "")) if images and isinstance(images[0], dict) else ""
        user_id = str(payload.get("id", ""))
        display = str(payload.get("display_name") or user_id)
        return cls(
            id=user_id,
            display_name=display,
            country=str(payload.get("country", "")),
            product=str(payload.get("product", "")),
            image_url=image_url,
        )


@dataclass(slots=True, frozen=True)
class SpotifyTrack:
    id: str
    uri: str
    name: str
    artists: tuple[str, ...] = field(default_factory=tuple)
    album: str = ""
    duration_ms: int = 0
    explicit: bool = False
    popularity: int = 0
    isrc: str = ""

    @property
    def artists_display(self) -> str:
        return ", ".join(self.artists) if self.artists else "Unknown Artist"

    @property
    def duration_display(self) -> str:
        total_sec = max(0, self.duration_ms // 1000)
        return f"{total_sec // 60}:{total_sec % 60:02d}"

    @classmethod
    def from_api(cls, payload: dict[str, Any]) -> SpotifyTrack | None:
        track_id = str(payload.get("id") or "").strip()
        uri = str(payload.get("uri") or "").strip()
        if not track_id and uri.startswith("spotify:track:"):
            track_id = uri.split(":")[-1]
        if not track_id:
            return None
        if not uri:
            uri = f"spotify:track:{track_id}"

        raw_artists = payload.get("artists") or []
        artists = tuple(
            str(a.get("name", "")).strip()
            for a in raw_artists
            if isinstance(a, dict) and str(a.get("name", "")).strip()
        )
        album_obj = payload.get("album") or {}
        album = str(album_obj.get("name", "")).strip() if isinstance(album_obj, dict) else ""
        ext_ids = payload.get("external_ids") or {}
        isrc = str(ext_ids.get("isrc", "")).strip().upper() if isinstance(ext_ids, dict) else ""

        return cls(
            id=track_id,
            uri=uri,
            name=str(payload.get("name", "")).strip() or "Untitled",
            artists=artists,
            album=album,
            duration_ms=int(payload.get("duration_ms") or 0),
            explicit=bool(payload.get("explicit", False)),
            popularity=int(payload.get("popularity") or 0),
            isrc=isrc,
        )


@dataclass(slots=True, frozen=True)
class SpotifyPlaylist:
    id: str
    name: str
    description: str = ""
    owner_id: str = ""
    public: bool | None = None
    track_count: int = 0
    snapshot_id: str = ""

    @classmethod
    def from_api(cls, payload: dict[str, Any]) -> SpotifyPlaylist | None:
        playlist_id = str(payload.get("id") or "").strip()
        if not playlist_id:
            return None
        owner = payload.get("owner") or {}
        owner_id = str(owner.get("id", "")) if isinstance(owner, dict) else ""
        tracks_obj = payload.get("items") or payload.get("tracks") or {}
        track_count = int(tracks_obj.get("total") or 0) if isinstance(tracks_obj, dict) else 0
        raw_public = payload.get("public")
        public = bool(raw_public) if isinstance(raw_public, bool) else None
        return cls(
            id=playlist_id,
            name=str(payload.get("name") or "Untitled Playlist"),
            description=str(payload.get("description") or ""),
            owner_id=owner_id,
            public=public,
            track_count=track_count,
            snapshot_id=str(payload.get("snapshot_id") or ""),
        )


@dataclass(slots=True, frozen=True)
class ExportReport:
    playlist_id: str
    playlist_name: str
    mode: str  # "create" | "append"
    added_count: int
    skipped_count: int = 0
    failed_count: int = 0
    errors: tuple[str, ...] = field(default_factory=tuple)

    @property
    def playlist_url(self) -> str:
        return f"https://open.spotify.com/playlist/{self.playlist_id}" if self.playlist_id else ""
