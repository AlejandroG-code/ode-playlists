"""PySide6 UI: 60fps lyrics stage, fullscreen/overlay window, control panel, and system tray."""

from __future__ import annotations

import math
import threading
import time

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetricsF, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSlider,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .config import Settings
from .geometry import clamp, star_path
from .icon_gen import make_app_icon
from .lyrics import LyricLine, Lyrics, LyricsStore
from .player import CiderClient, PlayerMonitor, Track
from .selftest import sample_lyrics
from .stt import BrowserSTT, is_browser_track
from .styles import ALL_STYLES, LyricStyle, draw_style
from .styles.classic import _current_line_index
from .styles.constellation import LayoutCache
from .system_linux import DisplayAwake, output_is_bluetooth, pin_window_all_workspaces
from .theme import AlbumPalette, LyricColors, LyricFont, color_from_hex, hex_from_color, with_alpha
from .word_icons import SHARED_WORD_ICONS


DARK_STYLESHEET = """
QWidget {
    background-color: #141418;
    color: #F2F2F7;
    font-family: Inter, "Noto Sans", sans-serif;
    font-size: 13px;
}
QLabel#title {
    font-size: 15px;
    font-weight: 600;
    color: #FFFFFF;
}
QLabel#subtitle {
    color: #A0A0B0;
    font-size: 12px;
}
QLabel#caption {
    color: #8E8E9E;
    font-size: 11px;
}
QFrame#divider {
    background-color: #2A2A34;
    max-height: 1px;
    min-height: 1px;
}
QPushButton {
    background-color: #24242E;
    color: #F2F2F7;
    border: 1px solid #343444;
    border-radius: 6px;
    padding: 6px 10px;
}
QPushButton:hover {
    background-color: #2F2F3D;
    border-color: #4A4A60;
}
QPushButton:pressed {
    background-color: #1E1E28;
}
QPushButton:disabled {
    color: #666677;
    background-color: #1B1B22;
}
QComboBox, QLineEdit {
    background-color: #1D1D25;
    color: #F2F2F7;
    border: 1px solid #343444;
    border-radius: 6px;
    padding: 5px 8px;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #2C2C38;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #FF8CBF;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QCheckBox {
    spacing: 8px;
}
"""


class AppModel(QObject):
    """Central state connecting PlayerMonitor, LyricsStore, settings, and Demo mode."""

    stateChanged = Signal()
    _lyricsReady = Signal(int, object)   # (seq, Lyrics | None)
    _paletteReady = Signal(int, object)  # (seq, AlbumPalette | None)

    def __init__(self, settings: Settings, start_demo: bool = False) -> None:
        super().__init__()
        self.settings = settings
        self.cider = CiderClient(settings)
        self.player = PlayerMonitor(self.cider)
        self.store = LyricsStore(self.cider)
        self.awake = DisplayAwake()
        self.stt = BrowserSTT()

        self.lyrics: Lyrics | None = None
        self.palette: AlbumPalette | None = None
        self.status: str = "Waiting for music"
        self.output_delay: float = 0.0
        self.demo_mode: bool = start_demo
        self._demo_start: float = time.monotonic()
        self._demo_lyrics: Lyrics = sample_lyrics()
        self._fetch_seq: int = 0
        self._stt_active_for_track: bool = False

        self._lyricsReady.connect(self._on_lyrics_ready)
        self._paletteReady.connect(self._on_palette_ready)
        self.stt.lineTranscribed.connect(self._on_stt_line)
        self.stt.statusChanged.connect(self._on_stt_status)
        self.player.trackChanged.connect(self._on_track_changed)
        self.player.playingChanged.connect(self._on_playing_changed)
        self.settings.changed.connect(self._on_model_setting_changed)

        if self.demo_mode:
            self.status = "Demo mode — sample lyrics"
            SHARED_WORD_ICONS.warm(self._demo_lyrics.lines)

        self.player.start()

    def active_lyrics(self) -> Lyrics | None:
        if self.demo_mode:
            return self._demo_lyrics
        return self.lyrics

    def song_time(self) -> float:
        if self.demo_mode:
            elapsed = time.monotonic() - self._demo_start
            return elapsed % 19.0  # 6 sample lines * 3s + 1s pause
        return self.player.position() - self.settings.lyrics_delay - self.output_delay

    def active_colors(self) -> LyricColors:
        if self.demo_mode:
            hl = QColor()
            hl.setRgbF(1.0, 0.55, 0.75, 1.0)
            return LyricColors(
                text=color_from_hex("#FFFFFFFF"),
                highlight=hl,
                secondary=color_from_hex("#FFFFFFB3"),
            )
        if self.settings.auto_sync_colors and self.palette is not None:
            return LyricColors(
                text=self.palette.text,
                highlight=self.palette.highlight,
                secondary=self.palette.secondary,
            )
        return LyricColors(
            text=color_from_hex(self.settings.text_hex),
            highlight=color_from_hex(self.settings.highlight_hex),
            secondary=color_from_hex(self.settings.secondary_hex),
        )

    def set_demo_mode(self, enabled: bool) -> None:
        self.demo_mode = enabled
        self._demo_start = time.monotonic()
        if enabled:
            SHARED_WORD_ICONS.warm(self._demo_lyrics.lines)
            self.status = "Demo mode — sample lyrics"
        else:
            if self.player.track is None:
                self.status = "Waiting for music"
            elif self.lyrics is not None:
                self.status = "Word-timed lyrics" if self.lyrics.word_timed else "Line-timed lyrics, word times estimated"
            else:
                self.status = "No lyrics for this song"
        self.stateChanged.emit()

    def _on_model_setting_changed(self, key: str, _val) -> None:
        if key == "browserStt":
            self._sync_stt()
        self.stateChanged.emit()

    def _on_playing_changed(self, _playing: bool) -> None:
        self._sync_stt()
        self.stateChanged.emit()

    def _on_track_changed(self, track: Track | None) -> None:
        self._fetch_seq += 1
        seq = self._fetch_seq
        self.stt.stop()
        self._stt_active_for_track = False
        self.lyrics = None
        self.palette = None
        self.output_delay = 0.2 if output_is_bluetooth() else 0.0

        if track is None:
            if not self.demo_mode:
                self.status = "Waiting for music"
            self.stateChanged.emit()
            return

        if not self.demo_mode:
            self.status = "Looking up lyrics…"
        self.stateChanged.emit()

        threading.Thread(
            target=self._fetch_track_data,
            args=(track, seq),
            daemon=True,
            name="lilt-lyrics-fetch",
        ).start()

    def _fetch_track_data(self, track: Track, seq: int) -> None:
        # Fetch lyrics first so they show up immediately, without waiting on album art.
        found = self.store.lyrics(track)
        if found is not None:
            SHARED_WORD_ICONS.warm(found.lines)
        self._lyricsReady.emit(seq, found)

        palette = self.store.palette_for(track)
        if palette is not None:
            self._paletteReady.emit(seq, palette)

    def _on_lyrics_ready(self, seq: int, found: Lyrics | None) -> None:
        if seq != self._fetch_seq:
            return
        self.lyrics = found
        if found is not None:
            self._stt_active_for_track = False
            self.stt.stop()
            if not self.demo_mode:
                self.status = (
                    "Word-timed lyrics"
                    if found.word_timed
                    else "Line-timed lyrics, word times estimated"
                )
        else:
            # Strictly browser-only fallback: if a browser is playing a video with no LRCLIB lyrics, use live STT.
            if is_browser_track(self.player.track) and bool(self.settings.get("browserStt", True)):
                self._stt_active_for_track = True
                self.lyrics = Lyrics(lines=[], word_timed=True)
                self._sync_stt()
            elif not self.demo_mode:
                self.status = "No lyrics for this song"
        self.stateChanged.emit()

    def _sync_stt(self) -> None:
        should_run = (
            self._stt_active_for_track
            and not self.demo_mode
            and bool(self.settings.get("browserStt", True))
            and is_browser_track(self.player.track)
            and self.player.is_playing
        )
        if should_run:
            if not self.stt.is_running:
                model_size = str(self.settings.get("sttModel", "tiny"))
                self.stt.start(self.song_time, model_size=model_size)
        else:
            if self.stt.is_running:
                self.stt.stop()
            if self._stt_active_for_track and not bool(self.settings.get("browserStt", True)):
                self.status = "No lyrics (Browser STT off)"

    def _on_stt_status(self, text: str) -> None:
        if self._stt_active_for_track and not self.demo_mode:
            self.status = text
            self.stateChanged.emit()

    def _on_stt_line(self, line: LyricLine) -> None:
        if not self._stt_active_for_track or self.demo_mode:
            return
        if self.lyrics is None:
            self.lyrics = Lyrics(lines=[], word_timed=True)
        self.lyrics.lines.append(line)
        if len(self.lyrics.lines) > 60:
            self.lyrics.lines = self.lyrics.lines[-60:]
        SHARED_WORD_ICONS.warm([line])
        self.stateChanged.emit()

    def shutdown(self) -> None:
        self.stt.stop()
        self.player.stop()
        self.awake.set(False)

    def _on_palette_ready(self, seq: int, palette: AlbumPalette | None) -> None:
        if seq != self._fetch_seq:
            return
        self.palette = palette
        self.stateChanged.emit()


class LyricsCanvas(QWidget):
    """60fps hardware-friendly QPainter canvas rendering the active Lilt style."""

    requestMenu = Signal()
    requestFullscreen = Signal()
    requestOverlay = Signal()
    requestIsland = Signal()

    def __init__(self, model: AppModel) -> None:
        super().__init__()
        self.model = model
        self._layouts = LayoutCache()
        self._t0 = time.monotonic()
        self._toast_text = ""
        self._toast_until = 0.0
        self.setAutoFillBackground(False)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        model.settings.changed.connect(self._on_setting_changed)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.update)
        self._timer.start(16)  # ~60 fps

    def _on_setting_changed(self, key: str, value) -> None:
        if key == "lyricStyle":
            st = LyricStyle.from_name(str(value))
            idx = ALL_STYLES.index(st) + 1
            self.show_toast(f"{idx}/{len(ALL_STYLES)} · {st.value}")
        elif key == "lyricsDelay":
            self.show_toast(f"Lyrics delay: {float(value):+.2f} s")

    def show_toast(self, text: str, duration: float = 1.8) -> None:
        self._toast_text = text
        self._toast_until = time.monotonic() + duration

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w, h = float(self.width()), float(self.height())
        painter.fillRect(0, 0, self.width(), self.height(), Qt.GlobalColor.black)

        lyrics = self.model.active_lyrics()
        if lyrics is None or not lyrics.lines:
            self._draw_idle(painter, w, h)
        else:
            style = LyricStyle.from_name(self.model.settings.lyric_style)
            font = LyricFont.from_name(self.model.settings.lyric_font)
            colors = self.model.active_colors()
            draw_style(
                style=style,
                painter=painter,
                width=w,
                height=h,
                lines=lyrics.lines,
                song_time=self.model.song_time(),
                clock=time.monotonic() - self._t0,
                colors=colors,
                font=font,
                lyric_scale=self.model.settings.lyric_scale,
                layout_cache=self._layouts,
            )

        self._draw_toast(painter, w, h)
        painter.end()

    def _draw_toast(self, painter: QPainter, w: float, _h: float) -> None:
        rem = self._toast_until - time.monotonic()
        if rem <= 0.0 or not self._toast_text:
            return
        alpha = min(1.0, rem / 0.45)
        painter.save()
        painter.setOpacity(alpha)
        qf = QFont("Inter", 12)
        qf.setWeight(QFont.Weight.Medium)
        painter.setFont(qf)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(self._toast_text) + 28
        th = 32
        rect = QRectF((w - tw) / 2.0, 22.0, tw, th)
        painter.setPen(QColor(255, 255, 255, 45))
        painter.setBrush(QColor(18, 18, 24, 210))
        painter.drawRoundedRect(rect, 16.0, 16.0)
        painter.setPen(QColor(245, 245, 250, 240))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._toast_text)
        painter.restore()

    def _draw_idle(self, painter: QPainter, w: float, h: float) -> None:
        track = self.model.player.track
        title = track.title if track else "Ode"
        sub = self.model.status if track else "Play music in Spotify, Cider, Firefox, VLC… or press D for Demo"
        painter.setPen(QColor(255, 255, 255, 190))
        f1 = QFont("Inter", 22)
        f1.setWeight(QFont.Weight.DemiBold)
        painter.setFont(f1)
        painter.drawText(QRectF(40, h / 2.0 - 44, w - 80, 40), Qt.AlignmentFlag.AlignCenter, title)

        painter.setPen(QColor(180, 180, 200, 140))
        f2 = QFont("Inter", 12)
        painter.setFont(f2)
        painter.drawText(QRectF(40, h / 2.0 + 4, w - 80, 30), Qt.AlignmentFlag.AlignCenter, sub)

        painter.setPen(QColor(130, 130, 150, 110))
        f3 = QFont("Inter", 10)
        painter.setFont(f3)
        painter.drawText(
            QRectF(40, h - 42, w - 80, 24),
            Qt.AlignmentFlag.AlignCenter,
            "Keys: ←/→ or 1–9 Style · I Floating Island · F Fullscreen · O Always-on-top · -/+ Delay · M Settings",
        )

    def mouseDoubleClickEvent(self, _event) -> None:
        self.requestFullscreen.emit()

    def _show_context_menu(self, pos) -> None:
        menu = QMenu(self)
        style_menu = menu.addMenu("Style")
        cur = self.model.settings.lyric_style
        for st in ALL_STYLES:
            act = QAction(st.value, style_menu)
            act.setCheckable(True)
            act.setChecked(st.value == cur)
            act.triggered.connect(lambda _c=False, name=st.value: self.model.settings.set("lyricStyle", name))
            style_menu.addAction(act)

        menu.addSeparator()
        act_prev = menu.addAction("Previous Track (P)")
        act_prev.triggered.connect(self.model.player.previous_track)
        act_pp = menu.addAction("Play / Pause (Space)")
        act_pp.triggered.connect(self.model.player.toggle_play_pause)
        act_next = menu.addAction("Next Track (N)")
        act_next.triggered.connect(self.model.player.next_track)
        menu.addSeparator()
        act_isl = menu.addAction("Toggle Floating Island (I)")
        act_isl.triggered.connect(self.requestIsland.emit)
        act_fs = menu.addAction("Toggle Fullscreen (F)")
        act_fs.triggered.connect(self.requestFullscreen.emit)
        act_top = menu.addAction("Toggle Always-on-Top Overlay (O)")
        act_top.triggered.connect(self.requestOverlay.emit)
        act_demo = menu.addAction("Toggle Demo Mode (D)")
        act_demo.setCheckable(True)
        act_demo.setChecked(self.model.demo_mode)
        act_demo.triggered.connect(lambda checked: self.model.set_demo_mode(checked))
        menu.addSeparator()
        act_cfg = menu.addAction("Open Settings Panel (M)")
        act_cfg.triggered.connect(self.requestMenu.emit)
        menu.exec(self.mapToGlobal(pos))


class LyricsWindow(QWidget):
    """Resizable dark lyrics window with Fullscreen and Always-on-Top overlay modes."""

    closed = Signal()

    def __init__(self, model: AppModel, on_open_panel, on_toggle_island) -> None:
        super().__init__()
        self.model = model
        self._on_open_panel = on_open_panel
        self._on_toggle_island = on_toggle_island
        self._always_on_top = model.settings.always_on_top

        self.setWindowTitle("Ode")
        self.setWindowIcon(make_app_icon())
        self.setMinimumSize(480, 300)
        self.setStyleSheet("background-color: #000000;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.canvas = LyricsCanvas(model)
        self.canvas.requestMenu.connect(self._on_open_panel)
        self.canvas.requestFullscreen.connect(self.toggle_fullscreen)
        self.canvas.requestOverlay.connect(self.toggle_always_on_top)
        self.canvas.requestIsland.connect(self._on_toggle_island)
        layout.addWidget(self.canvas)

        w = int(model.settings.get("windowW", 960))
        h = int(model.settings.get("windowH", 600))
        self.resize(max(480, w), max(300, h))
        x = int(model.settings.get("windowX", -1))
        y = int(model.settings.get("windowY", -1))
        if x >= 0 and y >= 0:
            self.move(x, y)

        if self._always_on_top:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

        self._bind_shortcuts()

    def _bind_shortcuts(self) -> None:
        for idx, style in enumerate(ALL_STYLES[:9], start=1):
            sc = QShortcut(QKeySequence(str(idx)), self)
            sc.activated.connect(lambda name=style.value: self.model.settings.set("lyricStyle", name))

        QShortcut(QKeySequence(Qt.Key.Key_Right), self).activated.connect(lambda: self._cycle_style(1))
        QShortcut(QKeySequence(Qt.Key.Key_Left), self).activated.connect(lambda: self._cycle_style(-1))
        QShortcut(QKeySequence("]"), self).activated.connect(lambda: self._cycle_style(1))
        QShortcut(QKeySequence("["), self).activated.connect(lambda: self._cycle_style(-1))
        QShortcut(QKeySequence("-"), self).activated.connect(lambda: self._nudge_delay(-0.10))
        QShortcut(QKeySequence("+"), self).activated.connect(lambda: self._nudge_delay(0.10))
        QShortcut(QKeySequence("="), self).activated.connect(lambda: self._nudge_delay(0.10))

        QShortcut(QKeySequence("I"), self).activated.connect(self._on_toggle_island)
        QShortcut(QKeySequence("F"), self).activated.connect(self.toggle_fullscreen)
        QShortcut(QKeySequence(Qt.Key.Key_F11), self).activated.connect(self.toggle_fullscreen)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self).activated.connect(self._exit_fullscreen)
        QShortcut(QKeySequence("O"), self).activated.connect(self.toggle_always_on_top)
        QShortcut(QKeySequence("M"), self).activated.connect(self._on_open_panel)
        QShortcut(QKeySequence("S"), self).activated.connect(self._on_open_panel)
        QShortcut(QKeySequence("D"), self).activated.connect(
            lambda: self.model.set_demo_mode(not self.model.demo_mode)
        )
        QShortcut(QKeySequence(Qt.Key.Key_Space), self).activated.connect(self.model.player.toggle_play_pause)
        QShortcut(QKeySequence("N"), self).activated.connect(self.model.player.next_track)
        QShortcut(QKeySequence("P"), self).activated.connect(self.model.player.previous_track)
        QShortcut(QKeySequence("Shift+B"), self).activated.connect(self._blacklist_current_artist)
        QShortcut(QKeySequence("Shift+Right"), self).activated.connect(self.model.player.next_track)
        QShortcut(QKeySequence("Shift+Left"), self).activated.connect(self.model.player.previous_track)

    def _cycle_style(self, delta: int) -> None:
        cur = LyricStyle.from_name(self.model.settings.lyric_style)
        idx = (ALL_STYLES.index(cur) + delta) % len(ALL_STYLES)
        self.model.settings.set("lyricStyle", ALL_STYLES[idx].value)

    def _nudge_delay(self, delta: float) -> None:
        new_val = round(max(-3.0, min(3.0, self.model.settings.lyrics_delay + delta)), 2)
        self.model.settings.set("lyricsDelay", new_val)

    def _blacklist_current_artist(self) -> None:
        state = getattr(self.model, "state", None)
        artist = str(getattr(state, "artist", "") or "").strip() if state else ""
        if not artist:
            return
        from .spotify import BlacklistStore

        BlacklistStore().add_artist(artist)
        self.model.status = f"Artista en Lista Negra: {artist}"
        self.model.stateChanged.emit()

    def open_window(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.model.awake.set(True)

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.model.awake.set(True)

    def _exit_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()

    def toggle_always_on_top(self) -> None:
        self._always_on_top = not self._always_on_top
        self.model.settings.set("alwaysOnTop", self._always_on_top)
        was_fs = self.isFullScreen()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._always_on_top)
        if was_fs:
            self.showFullScreen()
        else:
            self.show()
        self.raise_()

    def closeEvent(self, event) -> None:
        if not self.isFullScreen():
            self.model.settings.set("windowX", self.x())
            self.model.settings.set("windowY", self.y())
            self.model.settings.set("windowW", self.width())
            self.model.settings.set("windowH", self.height())
        self.model.awake.set(False)
        event.accept()
        self.closed.emit()


class FloatingIsland(QWidget):
    """Dynamic-Island-style always-on-top floating pill that stays visible while coding/working."""

    closed = Signal()

    def __init__(self, model: AppModel, on_open_main, on_open_panel) -> None:
        super().__init__(None)
        self.model = model
        self._on_open_main = on_open_main
        self._on_open_panel = on_open_panel
        self._t0 = time.monotonic()
        self._hovered = False
        self._drag_offset: QPointF | None = None

        self.setWindowTitle("Ode Island")
        self.setWindowIcon(make_app_icon())
        self._always_on_top = True
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        w = int(model.settings.get("islandWidth", 560))
        self.setFixedSize(max(320, min(960, w)), 64)
        self._restore_position()

        # Quick keyboard shortcuts when island is focused
        QShortcut(QKeySequence("-"), self).activated.connect(lambda: self._nudge_delay(-0.10))
        QShortcut(QKeySequence("+"), self).activated.connect(lambda: self._nudge_delay(0.10))
        QShortcut(QKeySequence("="), self).activated.connect(lambda: self._nudge_delay(0.10))
        QShortcut(QKeySequence(Qt.Key.Key_Space), self).activated.connect(self.model.player.toggle_play_pause)
        QShortcut(QKeySequence("N"), self).activated.connect(self.model.player.next_track)
        QShortcut(QKeySequence("P"), self).activated.connect(self.model.player.previous_track)
        QShortcut(QKeySequence("Shift+B"), self).activated.connect(self._blacklist_current_artist)
        QShortcut(QKeySequence("Shift+Right"), self).activated.connect(self.model.player.next_track)
        QShortcut(QKeySequence("Shift+Left"), self).activated.connect(self.model.player.previous_track)
        QShortcut(QKeySequence("M"), self).activated.connect(self._on_open_panel)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.update)
        self._timer.start(25)  # ~40 fps, ultra-lightweight while coding

    def _restore_position(self) -> None:
        x = int(self.model.settings.get("islandX", -1))
        y = int(self.model.settings.get("islandY", -1))
        if x >= 0 and y >= 0:
            self.move(x, y)
            return
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.x() + (geo.width() - self.width()) // 2, geo.y() + 14)

    def _nudge_delay(self, delta: float) -> None:
        new_val = round(max(-3.0, min(3.0, self.model.settings.lyrics_delay + delta)), 2)
        self.model.settings.set("lyricsDelay", new_val)

    def _blacklist_current_artist(self) -> None:
        state = getattr(self.model, "state", None)
        artist = str(getattr(state, "artist", "") or "").strip() if state else ""
        if not artist:
            return
        from .spotify import BlacklistStore

        BlacklistStore().add_artist(artist)
        self.model.status = f"Artista en Lista Negra: {artist}"
        self.model.stateChanged.emit()

    def set_island_width(self, width: int) -> None:
        cx = self.x() + self.width() // 2
        self.setFixedSize(width, 64)
        self.move(max(0, cx - width // 2), self.y())
        self.model.settings.set("islandWidth", width)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            # Check hover action buttons on the right side
            if self._hovered:
                pos = event.position()
                if self._btn_close_rect().contains(pos):
                    self._hide_island()
                    return
                if self._btn_expand_rect().contains(pos):
                    self._on_open_main()
                    return
                if self._btn_next_rect().contains(pos):
                    self.model.player.next_track()
                    return
                if self._btn_play_rect().contains(pos):
                    self.model.player.toggle_play_pause()
                    return
                if self._btn_prev_rect().contains(pos):
                    self.model.player.previous_track()
                    return

            # Prefer native compositor move on Wayland; fallback to manual move on X11
            wh = self.windowHandle()
            if wh is not None and wh.startSystemMove():
                return
            self._drag_offset = event.globalPosition() - QPointF(self.pos())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            target = event.globalPosition() - self._drag_offset
            self.move(int(target.x()), int(target.y()))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_offset is not None:
            self._drag_offset = None
            self.model.settings.set("islandX", self.x())
            self.model.settings.set("islandY", self.y())
        super().mouseReleaseEvent(event)

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        if self.isVisible():
            self.model.settings.set("islandX", self.x())
            self.model.settings.set("islandY", self.y())

    def mouseDoubleClickEvent(self, _event) -> None:
        self._on_open_main()

    def _btn_close_rect(self) -> QRectF:
        return QRectF(self.width() - 32, 18, 22, 28)

    def _btn_expand_rect(self) -> QRectF:
        return QRectF(self.width() - 56, 18, 22, 28)

    def _btn_next_rect(self) -> QRectF:
        return QRectF(self.width() - 82, 18, 24, 28)

    def _btn_play_rect(self) -> QRectF:
        return QRectF(self.width() - 108, 18, 24, 28)

    def _btn_prev_rect(self) -> QRectF:
        return QRectF(self.width() - 134, 18, 24, 28)

    def _show_context_menu(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction("⏮ Previous Track").triggered.connect(self.model.player.previous_track)
        menu.addAction("⏯ Play / Pause").triggered.connect(self.model.player.toggle_play_pause)
        menu.addAction("⏭ Next Track").triggered.connect(self.model.player.next_track)
        menu.addSeparator()
        act_open = menu.addAction("Open Full Lyrics Window")
        act_open.triggered.connect(self._on_open_main)
        act_top = menu.addAction("Always on Top")
        act_top.setCheckable(True)
        act_top.setChecked(self._always_on_top)
        act_top.triggered.connect(self.toggle_always_on_top)
        act_cfg = menu.addAction("Settings…")
        act_cfg.triggered.connect(self._on_open_panel)
        menu.addSeparator()

        size_menu = menu.addMenu("Island Width")
        for label, px in (("Compact (420px)", 420), ("Normal (560px)", 560), ("Wide (740px)", 740)):
            a = size_menu.addAction(label)
            a.setCheckable(True)
            a.setChecked(abs(self.width() - px) < 20)
            a.triggered.connect(lambda _c=False, w=px: self.set_island_width(w))

        delay_menu = menu.addMenu("Quick Sync Delay")
        delay_menu.addAction("Earlier (-0.15 s)").triggered.connect(lambda: self._nudge_delay(-0.15))
        delay_menu.addAction("Later (+0.15 s)").triggered.connect(lambda: self._nudge_delay(0.15))
        delay_menu.addAction("Reset (0.00 s)").triggered.connect(lambda: self.model.settings.set("lyricsDelay", 0.0))

        menu.addSeparator()
        act_hide = menu.addAction("Hide Floating Island")
        act_hide.triggered.connect(self._hide_island)
        menu.exec(self.mapToGlobal(pos))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(60, self._apply_sticky_state)

    def _apply_sticky_state(self) -> None:
        if self.isVisible():
            pin_window_all_workspaces(int(self.winId()), above=self._always_on_top)

    def toggle_always_on_top(self) -> None:
        self._always_on_top = not self._always_on_top
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._always_on_top)
        self.show()
        self.raise_()
        QTimer.singleShot(60, self._apply_sticky_state)

    def _hide_island(self) -> None:
        self.hide()
        self.model.settings.set("floatingIsland", False)
        self.closed.emit()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w, h = float(self.width()), float(self.height())
        colors = self.model.active_colors()
        clock = time.monotonic() - self._t0

        # Pill background + subtle highlight-tinted border
        pill = QRectF(2.0, 2.0, w - 4.0, h - 4.0)
        radius = (h - 4.0) / 2.0
        painter.setBrush(QColor(14, 14, 20, 232))
        border_alpha = 0.45 if self._hovered else 0.24
        painter.setPen(QPen(with_alpha(colors.highlight, border_alpha), 1.3))
        painter.drawRoundedRect(pill, radius, radius)

        # Left pulsing 4-point star
        star_cx = 28.0
        star_cy = h / 2.0
        pulse = 1.0 + 0.14 * math.sin(clock * 3.2) if self.model.player.is_playing or self.model.demo_mode else 0.85
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(colors.highlight)
        painter.drawPath(star_path(QPointF(star_cx, star_cy), 8.5 * pulse))

        # Compute text area (leave room for hover controls on right)
        left_x = 48.0
        right_pad = 146.0 if self._hovered else 24.0
        avail_w = max(80.0, w - left_x - right_pad)

        lyrics = self.model.active_lyrics()
        song_time = self.model.song_time()
        font_choice = LyricFont.from_name(self.model.settings.lyric_font)

        if lyrics and lyrics.lines:
            cur = _current_line_index(lyrics.lines, song_time)
            line = lyrics.lines[cur] if cur >= 0 else None
        else:
            line = None

        if line and line.words:
            full_text = " ".join(wd.text for wd in line.words)
            fsize = 18.0
            qf = font_choice.qfont(fsize, QFont.Weight.DemiBold)
            fm = QFontMetricsF(qf)
            total_w = fm.horizontalAdvance(full_text)
            if total_w > avail_w and total_w > 0:
                fsize = max(12.5, fsize * (avail_w / total_w))
                qf = font_choice.qfont(fsize, QFont.Weight.DemiBold)
                fm = QFontMetricsF(qf)
                total_w = fm.horizontalAdvance(full_text)

            painter.setFont(qf)
            text_y = (h - fm.height()) / 2.0 - (4.0 if self._hovered else 0.0)
            x = left_x + max(0.0, (avail_w - total_w) / 2.0)
            space_w = fm.horizontalAdvance(" ")

            painter.save()
            painter.setClipRect(QRectF(left_x, 4.0, avail_w, h - 8.0))
            for wd in line.words:
                ww = fm.horizontalAdvance(wd.text)
                dur = max(wd.end - wd.start, 0.06)
                prog = clamp((song_time - wd.start) / dur)
                active = wd.start <= song_time < wd.end + 0.14

                # Unsung base
                painter.setPen(with_alpha(colors.secondary, 0.45))
                painter.drawText(QRectF(x, text_y, ww + 4, fm.height()), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, wd.text)

                # Highlighted / sung sweep
                if prog > 0.0:
                    painter.save()
                    painter.setClipRect(QRectF(x, text_y - 2, (ww + 4) * prog, fm.height() + 4))
                    painter.setPen(colors.highlight if active else colors.text)
                    painter.drawText(QRectF(x, text_y, ww + 4, fm.height()), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, wd.text)
                    painter.restore()
                x += ww + space_w
            painter.restore()
        else:
            track = self.model.player.track
            fallback = f"{track.title} — {self.model.status}" if track else "Ode · Waiting for music…"
            qf = font_choice.qfont(14.5, QFont.Weight.Medium)
            painter.setFont(qf)
            painter.setPen(with_alpha(colors.secondary, 0.78))
            painter.drawText(
                QRectF(left_x, 0.0, avail_w, h),
                Qt.AlignmentFlag.AlignCenter,
                QFontMetricsF(qf).elidedText(fallback, Qt.TextElideMode.ElideRight, avail_w),
            )

        # Subtle track subtitle & quick controls on hover
        if self._hovered:
            track = self.model.player.track
            if track is not None:
                sub = f"{track.title} · {track.artist}" if track.artist else track.title
                fsub = QFont("Inter", 9)
                painter.setFont(fsub)
                painter.setPen(QColor(180, 180, 200, 155))
                painter.drawText(
                    QRectF(left_x, h - 18.0, avail_w, 14.0),
                    Qt.AlignmentFlag.AlignCenter,
                    QFontMetricsF(fsub).elidedText(sub, Qt.TextElideMode.ElideRight, avail_w),
                )

            fbtn = QFont("Inter", 12)
            painter.setFont(fbtn)
            painter.setPen(QColor(235, 235, 245, 225))
            play_glyph = "⏸" if self.model.player.is_playing else "▶"
            painter.drawText(self._btn_prev_rect(), Qt.AlignmentFlag.AlignCenter, "⏮")
            painter.drawText(self._btn_play_rect(), Qt.AlignmentFlag.AlignCenter, play_glyph)
            painter.drawText(self._btn_next_rect(), Qt.AlignmentFlag.AlignCenter, "⏭")
            painter.drawText(self._btn_expand_rect(), Qt.AlignmentFlag.AlignCenter, "⤢")
            painter.drawText(self._btn_close_rect(), Qt.AlignmentFlag.AlignCenter, "✕")

        painter.end()


class ColorSwatchButton(QPushButton):
    def __init__(self, label: str, initial_hex: str, on_pick) -> None:
        super().__init__()
        self._label = label
        self._hex = initial_hex
        self._on_pick = on_pick
        self.clicked.connect(self._choose)
        self.set_hex(initial_hex)

    def set_hex(self, hex_str: str) -> None:
        self._hex = hex_str
        c = color_from_hex(hex_str)
        self.setText(f"  {self._label}  ({hex_str[:7]})")
        self.setStyleSheet(
            f"QPushButton {{ text-align: left; border-left: 16px solid rgb({c.red()},{c.green()},{c.blue()}); }}"
        )

    def _choose(self) -> None:
        initial = color_from_hex(self._hex)
        picked = QColorDialog.getColor(
            initial,
            self,
            f"Choose {self._label}",
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if picked.isValid():
            new_hex = hex_from_color(picked)
            self.set_hex(new_hex)
            self._on_pick(new_hex)


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    return line


class ControlPanel(QWidget):
    """Settings & Now-Playing panel modeled after macOS Lilt's MenuBarExtra."""

    def __init__(self, model: AppModel, lyrics_window: LyricsWindow, on_toggle_island) -> None:
        super().__init__()
        self.model = model
        self.lyrics_window = lyrics_window
        self._on_toggle_island = on_toggle_island

        self.setWindowTitle("Ode")
        self.setWindowIcon(make_app_icon())
        self.setMinimumWidth(420)
        self.resize(1120, 740)
        self.setStyleSheet(
            DARK_STYLESHEET
            + """
            QWidget { background-color: #0B0D10; color: #F3F4F6; }
            QFrame#OdeTopBar {
                background-color: #13161C;
                border: 1px solid #1F242E;
                border-radius: 12px;
            }
            QPushButton#OdePillBtn {
                background-color: #1A1E26;
                border: 1px solid #282E3A;
                border-radius: 8px;
                padding: 6px 12px;
                color: #E5E7EB;
                font-weight: 600;
            }
            QPushButton#OdePillBtn:hover { background-color: #232936; }
            QPushButton#OdeAccentBtn {
                background-color: #1ED760;
                border: none;
                border-radius: 8px;
                padding: 6px 14px;
                color: #08100A;
                font-weight: 700;
            }
            QPushButton#OdeAccentBtn:hover { background-color: #2CE06C; }
            QTabWidget::pane { border: none; background: transparent; }
            QTabBar::tab {
                background: transparent;
                color: #8E96A4;
                padding: 9px 18px;
                font-weight: 600;
                border-bottom: 2px solid transparent;
            }
            QTabBar::tab:selected {
                color: #F3F4F6;
                border-bottom: 2px solid #1ED760;
            }
            """
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        # Unified minimalist top bar with Floating Lyrics & Fullscreen Lyrics triggers
        top_bar = QFrame()
        top_bar.setObjectName("OdeTopBar")
        tb_row = QHBoxLayout(top_bar)
        tb_row.setContentsMargins(14, 8, 12, 8)
        tb_row.setSpacing(10)

        brand = QLabel("✦ Ode")
        brand.setStyleSheet("font-size: 16px; font-weight: 800; color: #F9FAFB; letter-spacing: 0.4px;")
        self._header_now = QLabel("Sin reproducción activa")
        self._header_now.setStyleSheet("color: #8E96A4; font-size: 12px;")

        btn_float = QPushButton("✦ Letras Flotantes")
        btn_float.setObjectName("OdePillBtn")
        btn_float.setToolTip("Mostrar u ocultar la isla flotante de letras")
        btn_float.clicked.connect(self._on_toggle_island)

        btn_full = QPushButton("⛶ Pantalla Completa")
        btn_full.setObjectName("OdeAccentBtn")
        btn_full.setToolTip("Abrir letras animadas en pantalla completa")
        btn_full.clicked.connect(self._open_fullscreen_lyrics)

        from .ui_themes import UI_THEMES

        self._theme_combo = QComboBox()
        for tname in UI_THEMES:
            self._theme_combo.addItem(f"🎨 {tname}", tname)
        saved_theme = str(model.settings.get("uiTheme", "Midnight Purple"))
        t_idx = self._theme_combo.findData(saved_theme)
        if t_idx >= 0:
            self._theme_combo.setCurrentIndex(t_idx)
        self._theme_combo.currentIndexChanged.connect(self._on_ui_theme_changed)

        tb_row.addWidget(brand)
        tb_row.addWidget(self._header_now, stretch=1)

        self._btn_update = QPushButton("⬇ Actualizar")
        self._btn_update.setObjectName("OdeAccentBtn")
        self._btn_update.setVisible(False)
        self._btn_update.clicked.connect(self._open_changelog_dialog)

        btn_changelog = QPushButton("📜 Changelog")
        btn_changelog.setObjectName("OdePillBtn")
        btn_changelog.clicked.connect(self._open_changelog_dialog)

        tb_row.addWidget(self._btn_update)
        tb_row.addWidget(btn_changelog)
        tb_row.addWidget(self._theme_combo)
        tb_row.addWidget(btn_float)
        tb_row.addWidget(btn_full)
        outer.addWidget(top_bar)

        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        outer.addWidget(self.tabs, stretch=1)

        lyrics_scroll = QScrollArea()
        lyrics_scroll.setWidgetResizable(True)
        lyrics_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        lyrics_page = QWidget()
        root = QVBoxLayout(lyrics_page)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)
        lyrics_scroll.setWidget(lyrics_page)
        self.tabs.addTab(lyrics_scroll, "Letras y Estilos")

        # Now Playing
        self.lbl_title = QLabel("Nothing playing")
        self.lbl_title.setObjectName("title")
        self.lbl_title.setWordWrap(True)
        self.lbl_artist = QLabel("")
        self.lbl_artist.setObjectName("subtitle")
        self.lbl_artist.setWordWrap(True)
        self.lbl_status = QLabel(model.status)
        self.lbl_status.setObjectName("caption")
        self.lbl_status.setWordWrap(True)
        root.addWidget(self.lbl_title)
        root.addWidget(self.lbl_artist)
        root.addWidget(self.lbl_status)

        # Playback controls (Previous / Play-Pause / Next)
        row_play = QHBoxLayout()
        btn_prev = QPushButton("⏮ Prev")
        btn_prev.clicked.connect(model.player.previous_track)
        self.btn_play_pause = QPushButton("⏯ Play")
        self.btn_play_pause.clicked.connect(model.player.toggle_play_pause)
        btn_next = QPushButton("Next ⏭")
        btn_next.clicked.connect(model.player.next_track)
        row_play.addWidget(btn_prev)
        row_play.addWidget(self.btn_play_pause)
        row_play.addWidget(btn_next)
        root.addLayout(row_play)

        root.addWidget(_divider())

        # Style picker
        row_style = QHBoxLayout()
        row_style.addWidget(QLabel("Style"))
        self.cmb_style = QComboBox()
        for st in ALL_STYLES:
            self.cmb_style.addItem(st.value)
        self.cmb_style.setCurrentText(model.settings.lyric_style)
        self.cmb_style.currentTextChanged.connect(lambda v: model.settings.set("lyricStyle", v))
        row_style.addWidget(self.cmb_style, 1)
        root.addLayout(row_style)

        root.addWidget(_divider())

        # Colors
        lbl_col = QLabel("Color")
        lbl_col.setObjectName("caption")
        root.addWidget(lbl_col)

        self.chk_autosync = QCheckBox("Auto Sync from album")
        self.chk_autosync.setChecked(model.settings.auto_sync_colors)
        self.chk_autosync.toggled.connect(self._on_autosync_toggled)
        root.addWidget(self.chk_autosync)

        self.btn_text_col = ColorSwatchButton(
            "Lyric text", model.settings.text_hex, lambda h: model.settings.set("textColor", h)
        )
        self.btn_hl_col = ColorSwatchButton(
            "Highlight", model.settings.highlight_hex, lambda h: model.settings.set("highlightColor", h)
        )
        self.btn_sec_col = ColorSwatchButton(
            "Secondary text", model.settings.secondary_hex, lambda h: model.settings.set("secondaryColor", h)
        )
        root.addWidget(self.btn_text_col)
        root.addWidget(self.btn_hl_col)
        root.addWidget(self.btn_sec_col)

        btn_reset = QPushButton("Reset colors")
        btn_reset.clicked.connect(self._reset_colors)
        root.addWidget(btn_reset)

        # Font
        row_font = QHBoxLayout()
        row_font.addWidget(QLabel("Font"))
        self.cmb_font = QComboBox()
        for f in LyricFont:
            self.cmb_font.addItem(f.value)
        self.cmb_font.setCurrentText(LyricFont.from_name(model.settings.lyric_font).value)
        self.cmb_font.currentTextChanged.connect(lambda v: model.settings.set("lyricFont", v))
        row_font.addWidget(self.cmb_font, 1)
        root.addLayout(row_font)

        # Lyric size slider (0.60x to 1.60x)
        row_size = QHBoxLayout()
        row_size.addWidget(QLabel("Lyric size"))
        self.sld_size = QSlider(Qt.Orientation.Horizontal)
        self.sld_size.setRange(60, 160)
        self.sld_size.setSingleStep(5)
        self.sld_size.setValue(int(round(model.settings.lyric_scale * 100)))
        self.lbl_size = QLabel(f"{model.settings.lyric_scale:.2f}x")
        self.lbl_size.setFixedWidth(48)
        self.lbl_size.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.sld_size.valueChanged.connect(self._on_size_changed)
        row_size.addWidget(self.sld_size, 1)
        row_size.addWidget(self.lbl_size)
        root.addLayout(row_size)

        root.addWidget(_divider())

        # Window actions
        row_win = QHBoxLayout()
        btn_open = QPushButton("Open lyrics")
        btn_open.clicked.connect(self.lyrics_window.open_window)
        btn_fs = QPushButton("Full screen")
        btn_fs.clicked.connect(self.lyrics_window.toggle_fullscreen)
        row_win.addWidget(btn_open)
        row_win.addWidget(btn_fs)
        root.addLayout(row_win)

        row_extra = QHBoxLayout()
        btn_top = QPushButton("Always on top")
        btn_top.clicked.connect(self.lyrics_window.toggle_always_on_top)
        self.btn_demo = QPushButton("Demo mode")
        self.btn_demo.setCheckable(True)
        self.btn_demo.setChecked(model.demo_mode)
        self.btn_demo.toggled.connect(model.set_demo_mode)
        row_extra.addWidget(btn_top)
        row_extra.addWidget(self.btn_demo)
        root.addLayout(row_extra)

        self.btn_island = QPushButton("Floating Island (Mini Overlay)")
        self.btn_island.setCheckable(True)
        self.btn_island.setChecked(bool(model.settings.get("floatingIsland", False)))
        self.btn_island.clicked.connect(self._on_toggle_island)
        root.addWidget(self.btn_island)

        self.chk_browser_stt = QCheckBox("Browser Speech-to-Text (YouTube / web)")
        self.chk_browser_stt.setChecked(bool(model.settings.get("browserStt", True)))
        self.chk_browser_stt.toggled.connect(lambda v: model.settings.set("browserStt", v))
        root.addWidget(self.chk_browser_stt)

        # Lyrics delay slider (-3.00 s to +3.00 s)
        row_delay = QHBoxLayout()
        row_delay.addWidget(QLabel("Lyrics delay"))
        self.sld_delay = QSlider(Qt.Orientation.Horizontal)
        self.sld_delay.setRange(-300, 300)
        self.sld_delay.setSingleStep(5)
        self.sld_delay.setValue(int(round(model.settings.lyrics_delay * 100)))
        self.lbl_delay = QLabel(f"{model.settings.lyrics_delay:+.2f} s")
        self.lbl_delay.setFixedWidth(54)
        self.lbl_delay.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.sld_delay.valueChanged.connect(self._on_delay_changed)
        row_delay.addWidget(self.sld_delay, 1)
        row_delay.addWidget(self.lbl_delay)
        root.addLayout(row_delay)

        self.lbl_bt = QLabel("Bluetooth output: +0.20 s added automatically")
        self.lbl_bt.setObjectName("caption")
        self.lbl_bt.setVisible(False)
        root.addWidget(self.lbl_bt)

        root.addWidget(_divider())

        # Cider token
        self.txt_token = QLineEdit()
        self.txt_token.setPlaceholderText("Cider app token (optional)")
        self.txt_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_token.setText(model.settings.cider_token)
        self.txt_token.textChanged.connect(lambda v: model.settings.set("ciderToken", v.strip()))
        root.addWidget(self.txt_token)

        lbl_cider_hint = QLabel("Optional. For Apple word-timed lyrics: Cider → Settings → Connectivity")
        lbl_cider_hint.setObjectName("caption")
        lbl_cider_hint.setWordWrap(True)
        root.addWidget(lbl_cider_hint)

        root.addWidget(_divider())

        btn_quit = QPushButton("Quit Ode")
        btn_quit.clicked.connect(QApplication.instance().quit)
        root.addWidget(btn_quit)

        # Tab 2: Unified Spotify Playlist Studio
        from .playlist_ui import PlaylistStudioWindow

        self.playlist_studio = PlaylistStudioWindow(
            settings=model.settings,
            get_now_playing=self._current_now_playing,
        )
        self.tabs.addTab(self.playlist_studio, "Spotify Playlist Studio")

        self._sync_color_enabled()
        self._on_ui_theme_changed()
        self._update_info = None
        self._check_updates_async()
        model.stateChanged.connect(self.refresh)
        self.refresh()

    def _current_now_playing(self) -> tuple[str, str] | None:
        state = getattr(self.model, "state", None)
        if state is None:
            return None
        title = str(getattr(state, "title", "") or "").strip()
        artist = str(getattr(state, "artist", "") or "").strip()
        if not title and not artist:
            return None
        return (title, artist)

    def _open_fullscreen_lyrics(self) -> None:
        if not self.lyrics_window.isVisible():
            self.lyrics_window.open_window()
        if not self.lyrics_window.isFullScreen():
            self.lyrics_window.toggle_fullscreen()

    def _on_ui_theme_changed(self) -> None:
        tname = str(self._theme_combo.currentData() or "Midnight Purple")
        self.model.settings.set("uiTheme", tname)
        from .ui_themes import build_shell_stylesheet, get_ui_theme

        self.setStyleSheet(DARK_STYLESHEET + build_shell_stylesheet(get_ui_theme(tname)))
        self.playlist_studio.apply_theme(tname)

    def _check_updates_async(self) -> None:
        from PySide6.QtCore import QThread, Signal
        from .updater import check_for_updates

        class _UpdateWorker(QThread):
            done = Signal(object)

            def run(self) -> None:
                self.done.emit(check_for_updates())

        self._upd_worker = _UpdateWorker(self)
        self._upd_worker.done.connect(self._on_update_checked)
        self._upd_worker.start()

    def _on_update_checked(self, info) -> None:
        self._update_info = info
        if info.available and info.behind_count > 0:
            self._btn_update.setText(f"⬇ Actualizar ({info.behind_count})")
            self._btn_update.setVisible(True)
        else:
            self._btn_update.setVisible(False)

    def _open_changelog_dialog(self) -> None:
        from PySide6.QtWidgets import QDialog, QMessageBox, QTextEdit
        from .updater import apply_update, check_for_updates, restart_app

        info = self._update_info or check_for_updates()
        dlg = QDialog(self)
        dlg.setWindowTitle("Actualizaciones y Changelog — Ode")
        dlg.resize(560, 440)
        dlg.setStyleSheet(self.styleSheet())
        lay = QVBoxLayout(dlg)
        lay.setSpacing(10)

        if info.available:
            hdr = QLabel(f"Hay {info.behind_count} actualización(es) nueva(s) en la rama {info.current_branch}:")
            hdr.setStyleSheet("font-weight: 700; font-size: 14px;")
        else:
            hdr = QLabel(f"Ode está actualizado ({info.current_branch or 'local'}).")
            hdr.setStyleSheet("font-weight: 700; font-size: 14px;")
        lay.addWidget(hdr)

        view = QTextEdit()
        view.setReadOnly(True)
        lines: list[str] = []
        if info.pending_commits:
            lines.append("=== NUEVOS CAMBIOS DISPONIBLES ===")
            for c in info.pending_commits:
                lines.append(f"• [{c.date}] ({c.short_hash}) {c.subject}")
            lines.append("")
        if info.recent_changelog:
            lines.append("=== CHANGELOG RECIENTE ===")
            for c in info.recent_changelog:
                lines.append(f"• [{c.date}] ({c.short_hash}) {c.subject}")
        elif info.error:
            lines.append(info.error)
        view.setPlainText("\n".join(lines))
        lay.addWidget(view, stretch=1)

        btns = QHBoxLayout()
        btn_recheck = QPushButton("↻ Buscar de nuevo")
        btn_recheck.setObjectName("OdePillBtn")
        btn_recheck.clicked.connect(lambda: (self._check_updates_async(), dlg.accept()))
        btns.addWidget(btn_recheck)
        btns.addStretch()

        if info.available:
            btn_apply = QPushButton("⬇ Actualizar y reiniciar")
            btn_apply.setObjectName("OdeAccentBtn")

            def _do_update() -> None:
                ok, msg = apply_update()
                if ok:
                    QMessageBox.information(dlg, "Actualizado", "Ode se actualizó correctamente. Reiniciando...")
                    dlg.accept()
                    restart_app()
                else:
                    QMessageBox.warning(dlg, "No se pudo actualizar", msg)

            btn_apply.clicked.connect(_do_update)
            btns.addWidget(btn_apply)

        btn_close = QPushButton("Cerrar")
        btn_close.setObjectName("OdePillBtn")
        btn_close.clicked.connect(dlg.accept)
        btns.addWidget(btn_close)
        lay.addLayout(btns)
        dlg.exec()

    def _on_tab_changed(self, index: int) -> None:
        pass

    def show_playlists_tab(self) -> None:
        self.tabs.setCurrentIndex(1)
        self.show()
        self.raise_()
        self.activateWindow()

    def _on_autosync_toggled(self, checked: bool) -> None:
        self.model.settings.set("autoSyncColors", checked)
        self._sync_color_enabled()

    def _sync_color_enabled(self) -> None:
        disabled = self.chk_autosync.isChecked()
        self.btn_text_col.setDisabled(disabled)
        self.btn_hl_col.setDisabled(disabled)
        self.btn_sec_col.setDisabled(disabled)

    def _reset_colors(self) -> None:
        self.model.settings.reset_colors()
        self.btn_text_col.set_hex(self.model.settings.text_hex)
        self.btn_hl_col.set_hex(self.model.settings.highlight_hex)
        self.btn_sec_col.set_hex(self.model.settings.secondary_hex)

    def _on_size_changed(self, val: int) -> None:
        scale = val / 100.0
        self.lbl_size.setText(f"{scale:.2f}x")
        self.model.settings.set("lyricScale", scale)

    def _on_delay_changed(self, val: int) -> None:
        delay = val / 100.0
        self.lbl_delay.setText(f"{delay:+.2f} s")
        self.model.settings.set("lyricsDelay", delay)

    def refresh(self) -> None:
        track = self.model.player.track
        if track is not None:
            self.lbl_title.setText(track.title)
            self.lbl_artist.setText(f"{track.artist} · {track.source}" if track.artist else track.source)
            self.lbl_artist.setVisible(True)
            self._header_now.setText(f"♪ {track.title} — {track.artist}" if track.artist else f"♪ {track.title}")
        else:
            self.lbl_title.setText("Nothing playing")
            self.lbl_artist.setVisible(False)
            self._header_now.setText("Sin reproducción activa")

        self.lbl_status.setText(self.model.status)
        self.lbl_bt.setVisible(self.model.output_delay > 0)
        self.btn_play_pause.setText("⏸ Pause" if self.model.player.is_playing else "▶ Play")

        if self.cmb_style.currentText() != self.model.settings.lyric_style:
            self.cmb_style.blockSignals(True)
            self.cmb_style.setCurrentText(self.model.settings.lyric_style)
            self.cmb_style.blockSignals(False)

        if self.btn_demo.isChecked() != self.model.demo_mode:
            self.btn_demo.blockSignals(True)
            self.btn_demo.setChecked(self.model.demo_mode)
            self.btn_demo.blockSignals(False)

        isl_on = bool(self.model.settings.get("floatingIsland", False))
        if self.btn_island.isChecked() != isl_on:
            self.btn_island.blockSignals(True)
            self.btn_island.setChecked(isl_on)
            self.btn_island.blockSignals(False)

        delay_val = int(round(self.model.settings.lyrics_delay * 100))
        if self.sld_delay.value() != delay_val:
            self.sld_delay.blockSignals(True)
            self.sld_delay.setValue(delay_val)
            self.sld_delay.blockSignals(False)
            self.lbl_delay.setText(f"{self.model.settings.lyrics_delay:+.2f} s")


class LiltDesktopApp:
    """Wires together LyricsWindow, FloatingIsland, ControlPanel, and optional SystemTrayIcon."""

    def __init__(
        self,
        settings: Settings,
        start_demo: bool = False,
        start_fullscreen: bool = False,
        start_overlay: bool = False,
        start_island: bool = False,
        start_playlists: bool = False,
        use_tray: bool = True,
    ) -> None:
        self.model = AppModel(settings, start_demo=start_demo)
        self.lyrics_window = LyricsWindow(self.model, self.toggle_panel, self.toggle_island)
        self.island = FloatingIsland(self.model, self.open_full_window, self.toggle_panel)
        self.panel = ControlPanel(self.model, self.lyrics_window, self.toggle_island)
        self.tray: QSystemTrayIcon | None = None
        self._playlist_studio = None

        self.lyrics_window.closed.connect(self._on_view_closed)
        self.island.closed.connect(self._on_view_closed)
        QApplication.instance().aboutToQuit.connect(self.model.shutdown)

        if use_tray and QSystemTrayIcon.isSystemTrayAvailable():
            self._setup_tray()

        if start_overlay and not self.lyrics_window._always_on_top:
            self.lyrics_window.toggle_always_on_top()

        if start_island:
            self.model.settings.set("floatingIsland", True)
            self.island.show()
            self.island.raise_()
        elif start_fullscreen:
            self.model.settings.set("floatingIsland", False)
            self.lyrics_window.toggle_fullscreen()
        elif start_overlay:
            self.model.settings.set("floatingIsland", False)
            self.lyrics_window.open_window()
        else:
            # Open the single unified minimalist Ode Studio window by default;
            # floating or fullscreen lyrics only open when the user clicks them.
            self.model.settings.set("floatingIsland", False)
            self.panel.tabs.setCurrentIndex(1 if start_playlists else 0)
            self.panel.show()
            self.panel.raise_()

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_app_icon())
        self.tray.setToolTip("Ode — Word-by-word lyrics")
        menu = QMenu()

        menu.addAction("⏮ Previous Track").triggered.connect(self.model.player.previous_track)
        menu.addAction("⏯ Play / Pause").triggered.connect(self.model.player.toggle_play_pause)
        menu.addAction("⏭ Next Track").triggered.connect(self.model.player.next_track)
        menu.addSeparator()

        act_open = menu.addAction("Open Lyrics Window")
        act_open.triggered.connect(self.open_full_window)
        act_island = menu.addAction("Toggle Floating Island")
        act_island.triggered.connect(self.toggle_island)
        act_fs = menu.addAction("Toggle Full Screen")
        act_fs.triggered.connect(self.lyrics_window.toggle_fullscreen)
        act_panel = menu.addAction("Settings…")
        act_panel.triggered.connect(self.show_panel)
        act_playlists = menu.addAction("Spotify Playlist Studio…")
        act_playlists.triggered.connect(self.open_playlist_studio)
        menu.addSeparator()

        style_menu = menu.addMenu("Style")
        for st in ALL_STYLES:
            a = style_menu.addAction(st.value)
            a.triggered.connect(lambda _c=False, name=st.value: self.model.settings.set("lyricStyle", name))

        menu.addSeparator()
        act_quit = menu.addAction("Quit Ode")
        act_quit.triggered.connect(QApplication.instance().quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.toggle_panel()

    def open_full_window(self) -> None:
        if self.island.isVisible():
            self.island.hide()
            self.model.settings.set("floatingIsland", False)
        self.lyrics_window.open_window()

    def open_playlist_studio(self) -> None:
        self.panel.show_playlists_tab()

    def toggle_island(self) -> None:
        if self.island.isVisible():
            self.open_full_window()
        else:
            self.model.settings.set("floatingIsland", True)
            self.island.show()
            self.island.raise_()
            if self.lyrics_window.isFullScreen():
                self.lyrics_window.showNormal()
            self.lyrics_window.hide()
            self.model.awake.set(False)

    def _on_view_closed(self) -> None:
        if not self.panel.isVisible() and not self.lyrics_window.isVisible() and not self.island.isVisible():
            QApplication.instance().quit()

    def show_panel(self) -> None:
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def toggle_panel(self) -> None:
        if self.panel.isVisible():
            self.panel.hide()
        else:
            self.show_panel()
