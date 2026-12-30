"""Resilient Spotify Web API client (timeouts, 401 refresh, 429 Retry-After)."""

from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Sequence

from .auth import SpotifyAuth
from .curator import normalize_track_uri, subtract_tracks
from .models import (
    ExportReport,
    SpotifyApiError,
    SpotifyPlaylist,
    SpotifyRateLimitError,
    SpotifyTrack,
    SpotifyUser,
)

SPOTIFY_API_BASE = "https://api.spotify.com/v1"


class SpotifyClient:
    """Thin HTTP client for Spotify Web API endpoints used by Ode."""

    def __init__(
        self,
        auth: SpotifyAuth,
        timeout_seconds: float = 15.0,
        max_rate_limit_retries: int = 2,
    ) -> None:
        self._auth = auth
        self._timeout = timeout_seconds
        self._max_rate_limit_retries = max_rate_limit_retries

    def _request(
        self,
        method: str,
        path_or_url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
            url = path_or_url
        else:
            url = f"{SPOTIFY_API_BASE}/{path_or_url.lstrip('/')}"
        if params:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{urllib.parse.urlencode(params)}"

        data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
        retried_auth = False
        rate_retries = 0

        while True:
            token = self._auth.get_valid_access_token(force_refresh=retried_auth)
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            }
            if data is not None:
                headers["Content-Type"] = "application/json"

            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw.strip() else {}
            except urllib.error.HTTPError as exc:
                if exc.code == 401 and not retried_auth:
                    retried_auth = True
                    continue
                if exc.code == 429:
                    retry_after = float(exc.headers.get("Retry-After", "1") or 1)
                    if rate_retries < self._max_rate_limit_retries and retry_after <= 10.0:
                        rate_retries += 1
                        time.sleep(retry_after)
                        continue
                    raise SpotifyRateLimitError(retry_after) from exc

                body = exc.read().decode("utf-8", errors="replace")
                message = self._extract_error_message(body)
                raise SpotifyApiError(exc.code, message) from exc
            except urllib.error.URLError as exc:
                raise SpotifyApiError(0, f"Error de red: {exc.reason}") from exc

    @staticmethod
    def _extract_error_message(body: str) -> str:
        try:
            parsed = json.loads(body)
            if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
                return str(parsed["error"].get("message") or body)
        except Exception:
            pass
        return body.strip() or "Unknown Spotify API error"

    def get_current_user(self) -> SpotifyUser:
        """Fetch authenticated user's profile (GET /v1/me)."""
        payload = self._request("GET", "/me")
        return SpotifyUser.from_api(payload)

    def get_user_playlists(self, max_items: int = 200) -> list[SpotifyPlaylist]:
        """Fetch user's playlists with automatic pagination (GET /v1/me/playlists)."""
        playlists: list[SpotifyPlaylist] = []
        next_url: str | None = "/me/playlists"
        params: dict[str, Any] | None = {"limit": 50}

        while next_url and len(playlists) < max_items:
            payload = self._request("GET", next_url, params=params)
            params = None  # Subsequent `next` URLs already contain query params.
            for item in payload.get("items") or []:
                if not isinstance(item, dict):
                    continue
                pl = SpotifyPlaylist.from_api(item)
                if pl is not None:
                    playlists.append(pl)
                    if len(playlists) >= max_items:
                        break
            next_url = payload.get("next")

        return playlists

    def get_playlist_tracks(self, playlist_id: str, max_items: int = 500) -> list[SpotifyTrack]:
        """Fetch tracks from a playlist with pagination (GET /v1/playlists/{id}/items)."""
        tracks: list[SpotifyTrack] = []
        next_url: str | None = f"/playlists/{urllib.parse.quote(playlist_id)}/items"
        params: dict[str, Any] | None = {"limit": 100}

        while next_url and len(tracks) < max_items:
            payload = self._request("GET", next_url, params=params)
            params = None
            for entry in payload.get("items") or []:
                if not isinstance(entry, dict):
                    continue
                raw_track = entry.get("item") or entry.get("track")
                if not isinstance(raw_track, dict):
                    continue
                track = SpotifyTrack.from_api(raw_track)
                if track is not None:
                    tracks.append(track)
                    if len(tracks) >= max_items:
                        break
            next_url = payload.get("next")

        return tracks

    def search_tracks(self, query: str, limit: int = 30) -> list[SpotifyTrack]:
        """Search catalog tracks with pagination (Spotify caps /v1/search at 10 per page)."""
        q = query.strip()
        if not q:
            return []
        target = max(1, min(1500, limit))
        tracks: list[SpotifyTrack] = []
        offset = 0

        while len(tracks) < target:
            page_size = min(10, target - len(tracks))
            payload = self._request(
                "GET",
                "/search",
                params={"q": q, "type": "track", "limit": page_size, "offset": offset},
            )
            items = (payload.get("tracks") or {}).get("items") or []
            if not items:
                break
            for item in items:
                if isinstance(item, dict):
                    track = SpotifyTrack.from_api(item)
                    if track is not None:
                        tracks.append(track)
            offset += len(items)
            if len(items) < page_size:
                break

        return tracks[:target]

    def search_artist_ids(self, query: str, limit: int = 2) -> list[str]:
        """Search artist IDs by name (GET /v1/search?type=artist)."""
        q = query.strip()
        if not q:
            return []
        payload = self._request(
            "GET",
            "/search",
            params={"q": q, "type": "artist", "limit": max(1, min(10, limit))},
        )
        items = (payload.get("artists") or {}).get("items") or []
        return [
            str(item["id"]).strip()
            for item in items
            if isinstance(item, dict) and item.get("id")
        ]

    def get_artist_top_tracks(self, artist_id: str, market: str = "from_token") -> list[SpotifyTrack]:
        """Fetch an artist's top tracks (GET /v1/artists/{id}/top-tracks)."""
        payload = self._request(
            "GET",
            f"/artists/{urllib.parse.quote(artist_id)}/top-tracks",
            params={"market": market},
        )
        tracks: list[SpotifyTrack] = []
        for item in payload.get("tracks") or []:
            if isinstance(item, dict):
                track = SpotifyTrack.from_api(item)
                if track is not None:
                    tracks.append(track)
        return tracks

    def get_artist_albums(
        self,
        artist_id: str,
        *,
        limit: int = 10,
        include_groups: str = "album,single",
    ) -> list[dict[str, Any]]:
        """Fetch an artist's albums & singles (GET /v1/artists/{id}/albums)."""
        payload = self._request(
            "GET",
            f"/artists/{urllib.parse.quote(artist_id)}/albums",
            params={"limit": max(1, min(10, limit)), "include_groups": include_groups},
        )
        return [a for a in (payload.get("items") or []) if isinstance(a, dict)]

    def get_album_tracks(self, album_id: str, *, album_name: str = "") -> list[SpotifyTrack]:
        """Fetch tracks from an album (GET /v1/albums/{id}/tracks)."""
        payload = self._request(
            "GET",
            f"/albums/{urllib.parse.quote(album_id)}/tracks",
            params={"limit": 50},
        )
        tracks: list[SpotifyTrack] = []
        for item in payload.get("items") or []:
            if not isinstance(item, dict):
                continue
            if album_name and "album" not in item:
                item = {**item, "album": {"name": album_name}}
            t = SpotifyTrack.from_api(item)
            if t is not None:
                tracks.append(t)
        return tracks

    def remove_tracks_from_playlist(
        self,
        playlist_id: str,
        uris: Sequence[str],
        *,
        chunk_size: int = 100,
    ) -> int:
        """Remove track URIs in chunks of up to 100 (DELETE /v1/playlists/{id}/items)."""
        step = max(1, min(100, chunk_size))
        normalized = [u for u in (normalize_track_uri(x) for x in uris) if u]
        removed = 0
        for idx in range(0, len(normalized), step):
            batch = [{"uri": u} for u in normalized[idx : idx + step]]
            self._request(
                "DELETE",
                f"/playlists/{urllib.parse.quote(playlist_id)}/items",
                json_body={"tracks": batch},
            )
            removed += len(batch)
        return removed

    def get_devices(self) -> list[dict[str, Any]]:
        """List active Spotify Connect devices (GET /v1/me/player/devices)."""
        payload = self._request("GET", "/me/player/devices")
        return [d for d in (payload.get("devices") or []) if isinstance(d, dict)]

    def play_track(self, uri: str, device_id: str | None = None) -> None:
        """Start playback of a track on the active or selected Spotify Connect device."""
        clean_uri = normalize_track_uri(uri)
        if not clean_uri:
            return
        params = {"device_id": device_id} if device_id else None
        self._request("PUT", "/me/player/play", params=params, json_body={"uris": [clean_uri]})

    def queue_track(self, uri: str, device_id: str | None = None) -> None:
        """Add a track to the user's Spotify Connect playback queue."""
        clean_uri = normalize_track_uri(uri)
        if not clean_uri:
            return
        params: dict[str, Any] = {"uri": clean_uri}
        if device_id:
            params["device_id"] = device_id
        self._request("POST", "/me/player/queue", params=params)

    def upload_playlist_cover(self, playlist_id: str, jpeg_bytes: bytes) -> None:
        """Upload a base64-encoded JPEG cover image (<256 KB) to a Spotify playlist."""
        if len(jpeg_bytes) > 256 * 1024:
            raise ValueError("La portada JPEG supera el límite de 256 KB de Spotify.")
        token = self._auth.get_valid_access_token()
        b64_body = base64.b64encode(jpeg_bytes)
        url = f"{SPOTIFY_API_BASE}/playlists/{urllib.parse.quote(playlist_id)}/images"
        req = urllib.request.Request(
            url,
            data=b64_body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "image/jpeg",
            },
            method="PUT",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout):
                return
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise SpotifyApiError(exc.code, self._extract_error_message(body)) from exc

    def create_playlist(
        self,
        user_id: str,
        name: str,
        *,
        description: str = "",
        public: bool = False,
    ) -> SpotifyPlaylist:
        """Create a new Spotify playlist (POST /v1/me/playlists)."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("El nombre de la playlist no puede estar vacío.")
        payload = self._request(
            "POST",
            "/me/playlists",
            json_body={
                "name": clean_name,
                "description": description.strip(),
                "public": bool(public),
            },
        )
        pl = SpotifyPlaylist.from_api(payload)
        if pl is None:
            raise SpotifyApiError(500, "Spotify no devolvió el ID de la playlist creada.")
        return pl

    def add_tracks_to_playlist(
        self,
        playlist_id: str,
        uris: Sequence[str],
        *,
        chunk_size: int = 100,
        on_progress: Callable[[str], None] | None = None,
    ) -> tuple[int, int, list[str]]:
        """Add track URIs in chunks of up to 100 (POST /v1/playlists/{id}/tracks)."""
        step = max(1, min(100, chunk_size))
        normalized = [u for u in (normalize_track_uri(x) for x in uris) if u]
        added = 0
        failed = 0
        errors: list[str] = []
        total_chunks = (len(normalized) + step - 1) // step

        for idx in range(0, len(normalized), step):
            batch = normalized[idx : idx + step]
            chunk_num = (idx // step) + 1
            if on_progress is not None:
                on_progress(f"Exportando lote {chunk_num}/{total_chunks} ({len(batch)} tracks)...")
            try:
                self._request(
                    "POST",
                    f"/playlists/{urllib.parse.quote(playlist_id)}/items",
                    json_body={"uris": batch},
                )
                added += len(batch)
            except Exception as exc:
                failed += len(batch)
                errors.append(f"Lote {chunk_num}: {exc}")

        return added, failed, errors

    def export_tracks(
        self,
        tracks: Sequence[SpotifyTrack],
        *,
        user_id: str,
        mode: str = "create",
        playlist_name: str = "",
        description: str = "",
        public: bool = False,
        target_playlist_id: str = "",
        target_playlist_name: str = "",
        dry_run: bool = False,
        on_progress: Callable[[str], None] | None = None,
    ) -> ExportReport:
        """Create, append, or diff-sync a playlist, with optional dry-run simulation."""
        if not tracks:
            raise ValueError("No hay tracks en la vista previa para exportar.")

        skipped = 0
        to_export = list(tracks)

        if mode == "sync":
            if not target_playlist_id:
                raise ValueError("Selecciona una playlist destino para sincronizar.")
            if on_progress is not None:
                on_progress("Calculando Diff contra la playlist destino...")
            from .operations import compute_playlist_diff

            existing = self.get_playlist_tracks(target_playlist_id, max_items=1000)
            diff = compute_playlist_diff(to_export, existing)
            pl_id = target_playlist_id
            pl_name = target_playlist_name or target_playlist_id
            if dry_run:
                return ExportReport(
                    playlist_id=pl_id,
                    playlist_name=f"[DRY-RUN] {pl_name}",
                    mode="sync",
                    added_count=len(diff.to_add),
                    skipped_count=len(diff.unchanged),
                    failed_count=0,
                    errors=(f"Se eliminarían {len(diff.to_remove)} tracks sobrantes.",) if diff.to_remove else (),
                )
            if diff.to_remove:
                if on_progress is not None:
                    on_progress(f"Eliminando {len(diff.to_remove)} tracks sobrantes...")
                self.remove_tracks_from_playlist(pl_id, [t.uri for t in diff.to_remove])
            added, failed, errors = self.add_tracks_to_playlist(
                pl_id,
                [t.uri for t in diff.to_add],
                on_progress=on_progress,
            )
            return ExportReport(
                playlist_id=pl_id,
                playlist_name=pl_name,
                mode="sync",
                added_count=added,
                skipped_count=len(diff.unchanged),
                failed_count=failed,
                errors=tuple(errors),
            )

        if mode == "append":
            if not target_playlist_id:
                raise ValueError("Selecciona una playlist destino para anexar.")
            if on_progress is not None:
                on_progress("Verificando duplicados en la playlist destino...")
            existing = self.get_playlist_tracks(target_playlist_id, max_items=1000)
            to_export, skipped = subtract_tracks(to_export, excluded_tracks=existing)
            pl_id = target_playlist_id
            pl_name = target_playlist_name or target_playlist_id
            if dry_run:
                return ExportReport(
                    playlist_id=pl_id,
                    playlist_name=f"[DRY-RUN] {pl_name}",
                    mode="append",
                    added_count=len(to_export),
                    skipped_count=skipped,
                    failed_count=0,
                )
        else:
            if dry_run:
                return ExportReport(
                    playlist_id="",
                    playlist_name=f"[DRY-RUN] {playlist_name.strip()}",
                    mode="create",
                    added_count=len(to_export),
                    skipped_count=0,
                    failed_count=0,
                )
            if on_progress is not None:
                on_progress(f"Creando playlist '{playlist_name.strip()}'...")
            created = self.create_playlist(
                user_id,
                playlist_name,
                description=description,
                public=public,
            )
            pl_id = created.id
            pl_name = created.name

        if not to_export:
            return ExportReport(
                playlist_id=pl_id,
                playlist_name=pl_name,
                mode=mode,
                added_count=0,
                skipped_count=skipped,
                failed_count=0,
            )

        added, failed, errors = self.add_tracks_to_playlist(
            pl_id,
            [t.uri for t in to_export],
            on_progress=on_progress,
        )
        return ExportReport(
            playlist_id=pl_id,
            playlist_name=pl_name,
            mode=mode,
            added_count=added,
            skipped_count=skipped,
            failed_count=failed,
            errors=tuple(errors),
        )
