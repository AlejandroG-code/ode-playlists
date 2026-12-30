"""Saved Smart Playlist presets and headless CLI runner for Ode."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from ..config import Settings, config_dir
from .auth import SpotifyAuth
from .client import SpotifyClient
from .curator import ExplicitMode, FilterConfig
from .generator import SeedRequest, combine_playlists, generate_playlist_proposal
from .models import ExportReport


@dataclass(slots=True)
class SmartPreset:
    name: str
    kind: str = "generate"  # "generate" | "combine"
    queries: list[str] = field(default_factory=list)
    artist_names: list[str] = field(default_factory=list)
    mood_tags: list[str] = field(default_factory=list)
    source_playlist_ids: list[str] = field(default_factory=list)
    excluded_playlist_ids: list[str] = field(default_factory=list)
    set_operation: str = "union"  # "union" | "intersection" | "difference"
    shuffle: bool = False
    interleave: bool = False
    target_count: int = 30
    explicit_mode: str = "any"
    min_popularity: int = 0
    max_popularity: int = 100
    export_mode: str = "create"  # "create" | "append" | "sync"
    target_playlist_id: str = ""
    target_playlist_name: str = ""
    description: str = ""
    public: bool = False

    def to_filter_config(self) -> FilterConfig:
        try:
            exp = ExplicitMode(self.explicit_mode)
        except ValueError:
            exp = ExplicitMode.ANY
        return FilterConfig(
            target_count=max(1, self.target_count),
            explicit_mode=exp,
            min_popularity=self.min_popularity,
            max_popularity=self.max_popularity,
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SmartPreset:
        return cls(
            name=str(data.get("name") or "Untitled"),
            kind=str(data.get("kind") or "generate"),
            queries=list(data.get("queries") or []),
            artist_names=list(data.get("artist_names") or []),
            mood_tags=list(data.get("mood_tags") or []),
            source_playlist_ids=list(data.get("source_playlist_ids") or []),
            excluded_playlist_ids=list(data.get("excluded_playlist_ids") or []),
            set_operation=str(data.get("set_operation") or "union"),
            shuffle=bool(data.get("shuffle", False)),
            interleave=bool(data.get("interleave", False)),
            target_count=int(data.get("target_count") or 30),
            explicit_mode=str(data.get("explicit_mode") or "any"),
            min_popularity=int(data.get("min_popularity") or 0),
            max_popularity=int(data.get("max_popularity") or 100),
            export_mode=str(data.get("export_mode") or "create"),
            target_playlist_id=str(data.get("target_playlist_id") or ""),
            target_playlist_name=str(data.get("target_playlist_name") or ""),
            description=str(data.get("description") or ""),
            public=bool(data.get("public", False)),
        )


class PresetStore:
    """Persists named SmartPlaylist presets in ~/.config/ode/spotify_presets.json."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or (config_dir() / "spotify_presets.json")
        self._presets: dict[str, SmartPreset] = {}
        self._load()

    def _load(self) -> None:
        try:
            if not self._path.exists():
                return
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for item in raw:
                    if isinstance(item, dict) and item.get("name"):
                        p = SmartPreset.from_dict(item)
                        self._presets[p.name] = p
        except Exception:
            pass

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        data = [asdict(p) for p in self._presets.values()]
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._path)

    def list_names(self) -> list[str]:
        return sorted(self._presets.keys())

    def get(self, name: str) -> SmartPreset | None:
        return self._presets.get(name)

    def upsert(self, preset: SmartPreset) -> None:
        self._presets[preset.name] = preset
        self._save()

    def delete(self, name: str) -> None:
        if name in self._presets:
            del self._presets[name]
            self._save()


def run_preset_headless(
    preset_name: str,
    *,
    profile: str = "default",
    dry_run: bool = False,
    on_progress: Callable[[str], None] | None = None,
) -> ExportReport:
    """Execute a saved SmartPreset end-to-end without GUI (for CLI / cron / systemd)."""
    store = PresetStore()
    preset = store.get(preset_name)
    if preset is None:
        available = ", ".join(store.list_names()) or "(ninguno)"
        raise ValueError(f"Preset '{preset_name}' no encontrado. Disponibles: {available}")

    settings = Settings()
    auth = SpotifyAuth(
        client_id=settings.spotify_client_id,
        redirect_uri=settings.spotify_redirect_uri,
        profile=profile,
    )
    if not auth.is_authenticated:
        raise RuntimeError(
            f"El perfil '{profile}' no tiene sesión activa. Inicia sesión primero con `ode --playlists`."
        )

    client = SpotifyClient(auth)
    user = client.get_current_user()
    cfg = preset.to_filter_config()

    if preset.kind == "combine":
        bundle = combine_playlists(
            client,
            preset.source_playlist_ids,
            excluded_playlist_ids=preset.excluded_playlist_ids,
            filter_config=cfg,
            operation=preset.set_operation,
            shuffle=preset.shuffle,
            interleave=preset.interleave,
            on_progress=on_progress,
        )
    else:
        req = SeedRequest(
            queries=tuple(preset.queries),
            artist_names=tuple(preset.artist_names),
            mood_tags=tuple(preset.mood_tags),
            excluded_playlist_ids=tuple(preset.excluded_playlist_ids),
            filter_config=cfg,
        )
        bundle = generate_playlist_proposal(client, req, on_progress=on_progress)

    return client.export_tracks(
        bundle.curation.tracks,
        user_id=user.id,
        mode=preset.export_mode,
        playlist_name=preset.target_playlist_name or preset.name,
        description=preset.description,
        public=preset.public,
        target_playlist_id=preset.target_playlist_id,
        target_playlist_name=preset.target_playlist_name or preset.name,
        dry_run=dry_run,
        on_progress=on_progress,
    )
