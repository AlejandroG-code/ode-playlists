"""Now-playing readers for Linux: Cider local REST API + MPRIS2 over D-Bus."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import sys
import threading
import time
import urllib.request
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal

from .config import Settings


@dataclass(frozen=True)
class Track:
    title: str
    artist: str
    album: str
    source: str
    catalog_id: str | None = None
    duration: float | None = None
    art_url: str | None = None
    bus_name: str | None = None


@dataclass
class PlaybackState:
    track: Track
    position: float  # seconds
    is_playing: bool
    raw_position: float | None = None  # un-extrapolated player timestamp (e.g. Windows SMTC)


class CiderClient:
    """Talks to Cider's local REST API on port 10767."""

    BASE = "http://127.0.0.1:10767"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def token(self) -> str:
        return self._settings.cider_token

    def get(self, path: str, timeout: float = 1.5) -> dict | None:
        req = urllib.request.Request(
            self.BASE + path,
            headers={"apptoken": self.token},
        )
        return self._send(req, timeout)

    def post(self, path: str, body: dict, timeout: float = 10.0) -> dict | None:
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            self.BASE + path,
            data=payload,
            method="POST",
            headers={
                "apptoken": self.token,
                "content-type": "application/json",
            },
        )
        return self._send(req, timeout)

    def amapi(self, path: str) -> dict | None:
        return self.post("/api/v1/amapi/run-v3", {"path": path}, timeout=10.0)

    @staticmethod
    def _send(req: urllib.request.Request, timeout: float) -> dict | None:
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    return None
                data = json.loads(resp.read().decode("utf-8"))
                return data if isinstance(data, dict) else None
        except Exception:
            return None

    def current_time(self) -> float | None:
        resp = self.get("/api/v2/playback/time")
        if not resp:
            return None
        data = resp.get("data")
        if isinstance(data, dict) and isinstance(data.get("currentTime"), (int, float)):
            return float(data["currentTime"])
        return None

    def play_pause(self) -> None:
        self.post("/api/v1/playback/playpause", {}, timeout=1.5)

    def next_track(self) -> None:
        self.post("/api/v1/playback/next", {}, timeout=1.5)

    def previous_track(self) -> None:
        self.post("/api/v1/playback/previous", {}, timeout=1.5)

    def now_playing(self) -> PlaybackState | None:
        np = self.get("/api/v1/playback/now-playing")
        if not np:
            return None
        info = np.get("info")
        if not isinstance(info, dict) or not isinstance(info.get("name"), str):
            return None

        time_data = (self.get("/api/v2/playback/time") or {}).get("data") or {}
        state_data = (self.get("/api/v2/playback/state") or {}).get("data") or {}

        play_params = info.get("playParams") or {}
        catalog_id: str | None = None
        if isinstance(play_params.get("catalogId"), str):
            catalog_id = play_params["catalogId"]
        elif isinstance(play_params.get("id"), str) and play_params["id"].isdigit():
            catalog_id = play_params["id"]

        dur_ms = info.get("durationInMillis")
        duration = float(dur_ms) / 1000.0 if isinstance(dur_ms, (int, float)) else None
        art_url = None
        artwork = info.get("artwork")
        if isinstance(artwork, dict) and isinstance(artwork.get("url"), str):
            art_url = artwork["url"].replace("{w}", "300").replace("{h}", "300")

        track = Track(
            title=info["name"],
            artist=str(info.get("artistName") or ""),
            album=str(info.get("albumName") or ""),
            source="Cider",
            catalog_id=catalog_id,
            duration=duration,
            art_url=art_url,
        )
        return PlaybackState(
            track=track,
            position=float(time_data.get("currentTime") or 0.0),
            is_playing=state_data.get("state") == "playing",
        )


class MprisClient:
    """Reads now-playing state from any Linux MPRIS2 media player over session D-Bus."""

    PREFIX = "org.mpris.MediaPlayer2."
    OBJ_PATH = "/org/mpris/MediaPlayer2"
    PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"
    PROPS_IFACE = "org.freedesktop.DBus.Properties"

    def __init__(self) -> None:
        self._bus = None

    def _get_bus(self):
        if self._bus is not None:
            return self._bus
        try:
            import dbus

            self._bus = dbus.SessionBus()
            return self._bus
        except Exception:
            return None

    def _list_players(self) -> list[str]:
        bus = self._get_bus()
        if bus is None:
            return []
        try:
            names = bus.list_names()
            return sorted(str(n) for n in names if str(n).startswith(self.PREFIX))
        except Exception:
            return []

    @staticmethod
    def _friendly_name(bus_name: str) -> str:
        short = bus_name[len(MprisClient.PREFIX) :].split(".")[0]
        return short[:1].upper() + short[1:] if short else "MPRIS"

    def _read_player(self, bus_name: str) -> PlaybackState | None:
        bus = self._get_bus()
        if bus is None:
            return None
        try:
            obj = bus.get_object(bus_name, self.OBJ_PATH)
            props = obj.GetAll(self.PLAYER_IFACE, dbus_interface=self.PROPS_IFACE)
        except Exception:
            return None

        status = str(props.get("PlaybackStatus", "Stopped"))
        if status == "Stopped":
            return None

        meta = props.get("Metadata") or {}
        title = str(meta.get("xesam:title") or "").strip()
        if not title:
            return None

        raw_artist = meta.get("xesam:artist")
        if isinstance(raw_artist, (list, tuple)):
            artist = ", ".join(str(a) for a in raw_artist if str(a).strip())
        elif raw_artist is not None:
            artist = str(raw_artist)
        else:
            artist = ""

        album = str(meta.get("xesam:album") or "")
        length_us = meta.get("mpris:length")
        duration = float(length_us) / 1_000_000.0 if isinstance(length_us, (int, float)) and length_us > 0 else None
        art_url = str(meta.get("mpris:artUrl") or "") or None

        pos_us = props.get("Position")
        position = float(pos_us) / 1_000_000.0 if isinstance(pos_us, (int, float)) else 0.0

        track = Track(
            title=title,
            artist=artist,
            album=album,
            source=self._friendly_name(bus_name),
            duration=duration,
            art_url=art_url,
            bus_name=bus_name,
        )
        return PlaybackState(track=track, position=max(0.0, position), is_playing=(status == "Playing"))

    def now_playing(self) -> PlaybackState | None:
        paused_fallback: PlaybackState | None = None
        for bus_name in self._list_players():
            state = self._read_player(bus_name)
            if state is None:
                continue
            if state.is_playing:
                return state
            if paused_fallback is None:
                paused_fallback = state
        return paused_fallback

    def _call_player_method(self, method: str, bus_name: str | None = None) -> None:
        bus = self._get_bus()
        if bus is None:
            return
        targets = [bus_name] if bus_name else self._list_players()
        for name in targets:
            if not name:
                continue
            try:
                obj = bus.get_object(name, self.OBJ_PATH)
                getattr(obj, method)(dbus_interface=self.PLAYER_IFACE)
                return
            except Exception:
                continue

    def toggle_play_pause(self, bus_name: str | None = None) -> None:
        self._call_player_method("PlayPause", bus_name)

    def next_track(self, bus_name: str | None = None) -> None:
        self._call_player_method("Next", bus_name)

    def previous_track(self, bus_name: str | None = None) -> None:
        self._call_player_method("Previous", bus_name)


class WindowsMediaClient:
    """Reads now-playing state & controls playback on Windows 10/11 via SMTC (WinRT)."""

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._mgr_cls = None
        if sys.platform == "win32":
            for mod_name in ("winrt.windows.media.control", "winsdk.windows.media.control"):
                try:
                    mod = __import__(mod_name, fromlist=["GlobalSystemMediaTransportControlsSessionManager"])
                    self._mgr_cls = getattr(mod, "GlobalSystemMediaTransportControlsSessionManager", None)
                    if self._mgr_cls is not None:
                        break
                except Exception:
                    continue

    def _run_coro(self, coro):
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
        return self._loop.run_until_complete(coro)

    async def _get_session(self):
        if self._mgr_cls is None:
            return None
        mgr = await self._mgr_cls.request_async()
        sessions = list(mgr.get_sessions())
        # Prefer an actively playing session (status == 4 in WinRT PlaybackStatus)
        for s in sessions:
            try:
                info = s.get_playback_info()
                if info and int(info.playback_status) == 4:
                    return s
            except Exception:
                continue
        return mgr.get_current_session()

    async def _now_playing_async(self) -> PlaybackState | None:
        session = await self._get_session()
        if session is None:
            return None
        props = await session.try_get_media_properties_async()
        if props is None:
            return None
        title = str(getattr(props, "title", "") or "").strip()
        if not title:
            return None
        artist = str(getattr(props, "artist", "") or "").strip()
        album = str(getattr(props, "album_title", "") or "").strip()

        info = session.get_playback_info()
        status = int(info.playback_status) if info is not None else 0
        is_playing = status == 4  # Playing

        tl = session.get_timeline_properties()
        raw_pos = 0.0
        position = 0.0
        duration = None
        if tl is not None:
            try:
                raw_pos = max(0.0, tl.position.total_seconds())
                position = raw_pos
                end_s = tl.end_time.total_seconds()
                if end_s > 0:
                    duration = end_s
                # Windows SMTC freezes tl.position between updates; extrapolate using last_updated_time.
                if is_playing:
                    updated = getattr(tl, "last_updated_time", None)
                    if updated is not None:
                        if updated.tzinfo is None:
                            updated = updated.replace(tzinfo=timezone.utc)
                        age = (datetime.now(timezone.utc) - updated).total_seconds()
                        if 0.0 <= age < 600.0:
                            position = raw_pos + age
                            if duration is not None:
                                position = min(position, duration)
            except Exception:
                pass

        app_id = str(getattr(session, "source_app_user_model_id", "") or "Windows")
        source = app_id.split("!")[0].split(".")[-1].replace(".exe", "") or "Windows"
        source = source[:1].upper() + source[1:]

        track = Track(
            title=title,
            artist=artist,
            album=album,
            source=source,
            duration=duration,
        )
        return PlaybackState(
            track=track,
            position=position,
            is_playing=is_playing,
            raw_position=raw_pos,
        )

    def now_playing(self) -> PlaybackState | None:
        if self._mgr_cls is None:
            return None
        try:
            return self._run_coro(self._now_playing_async())
        except Exception:
            return None

    def _call_async(self, method_name: str) -> None:
        if self._mgr_cls is None:
            return
        async def _do():
            s = await self._get_session()
            if s is not None:
                await getattr(s, method_name)()
        try:
            self._run_coro(_do())
        except Exception:
            pass

    def toggle_play_pause(self, _bus_name: str | None = None) -> None:
        self._call_async("try_toggle_play_pause_async")

    def next_track(self, _bus_name: str | None = None) -> None:
        self._call_async("try_skip_next_async")

    def previous_track(self, _bus_name: str | None = None) -> None:
        self._call_async("try_skip_previous_async")


class PlayerMonitor(QObject):
    """Polls Cider & MPRIS2 on a background thread and smoothly predicts song position."""

    trackChanged = Signal(object)   # Track | None
    playingChanged = Signal(bool)

    def __init__(self, cider: CiderClient) -> None:
        super().__init__()
        self._cider = cider
        self._mpris = WindowsMediaClient() if sys.platform == "win32" else MprisClient()
        self._lock = threading.Lock()
        self._track: Track | None = None
        self._is_playing = False
        self._anchor_pos = 0.0
        self._anchor_time = time.monotonic()
        self._last_reported = -1.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def track(self) -> Track | None:
        with self._lock:
            return self._track

    @property
    def is_playing(self) -> bool:
        with self._lock:
            return self._is_playing

    def position(self) -> float:
        with self._lock:
            if self._is_playing:
                return self._anchor_pos + (time.monotonic() - self._anchor_time)
            return self._anchor_pos

    def toggle_play_pause(self) -> None:
        t = self.track
        if t and t.source == "Cider":
            self._cider.play_pause()
            return
        self._mpris.toggle_play_pause(t.bus_name if t else None)

    def next_track(self) -> None:
        t = self.track
        if t and t.source == "Cider":
            self._cider.next_track()
            return
        self._mpris.next_track(t.bus_name if t else None)

    def previous_track(self) -> None:
        t = self.track
        if t and t.source == "Cider":
            self._cider.previous_track()
            return
        self._mpris.previous_track(t.bus_name if t else None)

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="lilt-player-poll")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        tick = 0
        while not self._stop.is_set():
            if tick % 5 == 0:
                self._poll()
            else:
                with self._lock:
                    is_cider_playing = (
                        self._track is not None
                        and self._track.source == "Cider"
                        and self._is_playing
                    )
                if is_cider_playing:
                    t = self._cider.current_time()
                    if t is not None:
                        self._absorb(t, is_cider=True)
            tick += 1
            self._stop.wait(0.1)

    def _poll(self) -> None:
        cider_state = self._cider.now_playing()
        if cider_state and cider_state.is_playing:
            self._apply(cider_state)
            return
        mpris_state = self._mpris.now_playing()
        if mpris_state and mpris_state.is_playing:
            self._apply(mpris_state)
            return
        self._apply(cider_state or mpris_state)

    def _apply(self, state: PlaybackState | None) -> None:
        track_emit = None
        emit_track = False
        playing_emit = False
        emit_playing = False

        with self._lock:
            if state is None:
                if self._track is not None:
                    self._track = None
                    emit_track = True
                    track_emit = None
                if self._is_playing:
                    self._is_playing = False
                    emit_playing = True
                    playing_emit = False
            else:
                changed = (state.track != self._track) or (state.is_playing != self._is_playing)
                if state.track != self._track:
                    self._track = state.track
                    emit_track = True
                    track_emit = state.track
                if state.is_playing != self._is_playing:
                    self._is_playing = state.is_playing
                    emit_playing = True
                    playing_emit = state.is_playing
                if changed:
                    self._anchor_pos = state.position
                    self._anchor_time = time.monotonic()
                    self._last_reported = state.raw_position if state.raw_position is not None else state.position
                else:
                    self._absorb_locked(
                        state.position,
                        is_cider=(state.track.source == "Cider"),
                        raw_pos=state.raw_position,
                    )

        try:
            if emit_track:
                self.trackChanged.emit(track_emit)
            if emit_playing:
                self.playingChanged.emit(playing_emit)
        except RuntimeError:
            pass

    def _absorb(self, reported: float, is_cider: bool, raw_pos: float | None = None) -> None:
        with self._lock:
            self._absorb_locked(reported, is_cider, raw_pos)

    def _absorb_locked(self, reported: float, is_cider: bool, raw_pos: float | None = None) -> None:
        key = raw_pos if raw_pos is not None else reported
        fresh = abs(key - self._last_reported) > 1e-4
        self._last_reported = key
        now = time.monotonic()
        current = self._anchor_pos + (now - self._anchor_time) if self._is_playing else self._anchor_pos
        error = current - reported

        # Never snap backward on a stale/frozen timestamp (common in Windows SMTC & Cider).
        if not fresh and self._is_playing:
            return

        if abs(error) > 1.5:
            self._anchor_pos = reported
            self._anchor_time = now
        elif is_cider and fresh:
            self._anchor_pos = reported + 0.05
            self._anchor_time = now
        elif fresh and abs(error) > 0.35:
            self._anchor_pos = reported
            self._anchor_time = now
