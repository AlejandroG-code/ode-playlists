"""Persistent configuration stored in ~/.config/lilt-linux/settings.json."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

DEFAULTS: dict[str, Any] = {
    "ciderToken": "",
    "textColor": "#FFFFFFFF",
    "highlightColor": "#FFFFFFFF",
    "secondaryColor": "#FFFFFFB3",
    "autoSyncColors": True,
    "lyricFont": "Sans",
    "lyricsDelay": 0.0,
    "lyricScale": 1.0,
    "lyricStyle": "Constellation",
    "alwaysOnTop": False,
    "floatingIsland": False,
    "browserStt": True,
    "sttModel": "tiny",
    "islandX": -1,
    "islandY": -1,
    "islandWidth": 560,
    "windowX": -1,
    "windowY": -1,
    "windowW": 960,
    "windowH": 600,
    "spotifyClientId": "",
    "spotifyRedirectUri": "http://127.0.0.1:8888/callback",
    "uiTheme": "Midnight Purple",
}


def config_dir() -> Path:
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "Ode"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "ode"


class Settings(QObject):
    """Thread-safe persistent settings with change notifications."""

    changed = Signal(str, object)

    def __init__(self, path: Path | None = None) -> None:
        super().__init__()
        self._path = path or (config_dir() / "settings.json")
        self._data: dict[str, Any] = dict(DEFAULTS)
        self._load()

    def _load(self) -> None:
        try:
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for k, v in raw.items():
                        if k in DEFAULTS:
                            self._data[k] = v
        except Exception:
            pass

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except Exception:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any) -> None:
        if self._data.get(key) == value:
            return
        self._data[key] = value
        self._save()
        self.changed.emit(key, value)

    @property
    def cider_token(self) -> str:
        return str(self._data.get("ciderToken", ""))

    @property
    def lyric_scale(self) -> float:
        val = float(self._data.get("lyricScale", 1.0))
        return 1.0 if val <= 0 else val

    @property
    def lyrics_delay(self) -> float:
        return float(self._data.get("lyricsDelay", 0.0))

    @property
    def auto_sync_colors(self) -> bool:
        return bool(self._data.get("autoSyncColors", True))

    @property
    def text_hex(self) -> str:
        return str(self._data.get("textColor", DEFAULTS["textColor"]))

    @property
    def highlight_hex(self) -> str:
        return str(self._data.get("highlightColor", DEFAULTS["highlightColor"]))

    @property
    def secondary_hex(self) -> str:
        return str(self._data.get("secondaryColor", DEFAULTS["secondaryColor"]))

    @property
    def lyric_font(self) -> str:
        return str(self._data.get("lyricFont", DEFAULTS["lyricFont"]))

    @property
    def lyric_style(self) -> str:
        return str(self._data.get("lyricStyle", DEFAULTS["lyricStyle"]))

    @property
    def always_on_top(self) -> bool:
        return bool(self._data.get("alwaysOnTop", False))

    @property
    def spotify_client_id(self) -> str:
        env_val = os.environ.get("ODE_SPOTIFY_CLIENT_ID", "").strip()
        if env_val:
            return env_val
        return str(self._data.get("spotifyClientId", "")).strip()

    @property
    def spotify_redirect_uri(self) -> str:
        env_val = os.environ.get("ODE_SPOTIFY_REDIRECT_URI", "").strip()
        if env_val:
            return env_val
        val = str(self._data.get("spotifyRedirectUri", "")).strip()
        return val or str(DEFAULTS["spotifyRedirectUri"])

    def reset_colors(self) -> None:
        self.set("textColor", DEFAULTS["textColor"])
        self.set("highlightColor", DEFAULTS["highlightColor"])
        self.set("secondaryColor", DEFAULTS["secondaryColor"])


_SHARED_SETTINGS: Settings | None = None


def shared_settings() -> Settings:
    global _SHARED_SETTINGS
    if _SHARED_SETTINGS is None:
        _SHARED_SETTINGS = Settings()
    return _SHARED_SETTINGS
