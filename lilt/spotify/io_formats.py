"""Standard playlist import/export in JSON, CSV, and M3U8 formats."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Sequence

from .curator import normalize_track_id, normalize_track_uri
from .models import SpotifyTrack


def export_tracks_to_file(tracks: Sequence[SpotifyTrack], path: Path) -> int:
    """Export tracks to .json, .csv, or .m3u8 based on file extension."""
    ext = path.suffix.lower()
    path.parent.mkdir(parents=True, exist_ok=True)

    if ext == ".json":
        data = [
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
            for t in tracks
        ]
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return len(tracks)

    if ext == ".csv":
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["id", "uri", "name", "artists", "album", "duration_ms", "explicit", "popularity", "isrc"])
            for t in tracks:
                writer.writerow([
                    t.id,
                    t.uri,
                    t.name,
                    "; ".join(t.artists),
                    t.album,
                    t.duration_ms,
                    t.explicit,
                    t.popularity,
                    t.isrc,
                ])
        return len(tracks)

    if ext in (".m3u", ".m3u8"):
        lines = ["#EXTM3U"]
        for t in tracks:
            sec = max(0, t.duration_ms // 1000)
            lines.append(f"#EXTINF:{sec},{t.artists_display} - {t.name}")
            lines.append(t.uri or f"https://open.spotify.com/track/{t.id}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(tracks)

    raise ValueError(f"Formato no soportado: {ext}. Usa .json, .csv o .m3u8")


def import_tracks_from_file(path: Path) -> list[SpotifyTrack]:
    """Import tracks from .json, .csv, or .m3u8."""
    ext = path.suffix.lower()
    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo: {path}")

    tracks: list[SpotifyTrack] = []
    if ext == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            for item in raw:
                if not isinstance(item, dict):
                    continue
                tid = normalize_track_id(str(item.get("id") or item.get("uri") or ""))
                if not tid:
                    continue
                artists = tuple(str(a).strip() for a in (item.get("artists") or []) if str(a).strip())
                tracks.append(
                    SpotifyTrack(
                        id=tid,
                        uri=normalize_track_uri(tid),
                        name=str(item.get("name") or "Untitled"),
                        artists=artists,
                        album=str(item.get("album") or ""),
                        duration_ms=int(item.get("duration_ms") or 0),
                        explicit=bool(item.get("explicit", False)),
                        popularity=int(item.get("popularity") or 0),
                        isrc=str(item.get("isrc") or ""),
                    )
                )
        return tracks

    if ext == ".csv":
        with path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                tid = normalize_track_id(str(row.get("id") or row.get("uri") or ""))
                if not tid:
                    continue
                raw_artists = str(row.get("artists") or "")
                artists = tuple(a.strip() for a in raw_artists.replace(";", ",").split(",") if a.strip())
                tracks.append(
                    SpotifyTrack(
                        id=tid,
                        uri=normalize_track_uri(tid),
                        name=str(row.get("name") or "Untitled"),
                        artists=artists,
                        album=str(row.get("album") or ""),
                        duration_ms=int(row.get("duration_ms") or 0),
                        explicit=str(row.get("explicit", "")).lower() in ("true", "1", "yes"),
                        popularity=int(row.get("popularity") or 0),
                        isrc=str(row.get("isrc") or ""),
                    )
                )
        return tracks

    if ext in (".m3u", ".m3u8"):
        pending_title = ""
        pending_artist = ""
        pending_sec = 0
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("#EXTINF:"):
                meta = line[len("#EXTINF:") :]
                sec_part, _, label = meta.partition(",")
                try:
                    pending_sec = max(0, int(sec_part.strip()))
                except ValueError:
                    pending_sec = 0
                if " - " in label:
                    pending_artist, pending_title = label.split(" - ", 1)
                else:
                    pending_title = label
                continue
            if line.startswith("#"):
                continue
            tid = normalize_track_id(line)
            if tid:
                tracks.append(
                    SpotifyTrack(
                        id=tid,
                        uri=normalize_track_uri(tid),
                        name=pending_title.strip() or tid,
                        artists=(pending_artist.strip(),) if pending_artist.strip() else (),
                        duration_ms=pending_sec * 1000,
                    )
                )
            pending_title = ""
            pending_artist = ""
            pending_sec = 0
        return tracks

    raise ValueError(f"Formato no soportado: {ext}. Usa .json, .csv o .m3u8")
