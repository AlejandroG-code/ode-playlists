"""Ultra-clean, Spotify/Duolingo-inspired Playlist Studio for Ode."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QPointF, Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .config import Settings, shared_settings
from .ui_themes import UI_THEMES, build_studio_stylesheet, get_ui_theme
from .spotify.library_qa import LibraryIndex, LibraryQueryResult, query_library
from .spotify import (
    COVER_TEMPLATES,
    BlacklistStore,
    ExplicitMode,
    ExportReport,
    FilterConfig,
    PresetStore,
    ProposalBundle,
    SeedRequest,
    SmartPreset,
    SpotifyAuth,
    SpotifyClient,
    SpotifyPlaylist,
    SpotifyTrack,
    SpotifyUser,
    combine_playlists,
    curate_tracks,
    discover_deep_cuts,
    export_tracks_to_file,
    find_new_releases,
    generate_playlist_cover_jpeg,
    generate_playlist_proposal,
    import_tracks_from_file,
    list_profiles,
    parse_csv_tokens,
    precache_lyrics_for_tracks,
    resolve_freeform_tracks,
    smart_interleave,
)

_STYLESHEET = """
QWidget#PlaylistStudio {
    background-color: #090B0E;
    color: #F3F4F6;
    font-size: 14px;
}
QFrame#Sidebar {
    background-color: #0F1217;
    border: 1px solid #1C2029;
    border-radius: 16px;
}
QFrame#HeroCard {
    background-color: #13171E;
    border: 1px solid #1F2530;
    border-radius: 16px;
}
QLabel#PageTitle {
    font-size: 24px;
    font-weight: 800;
    color: #FFFFFF;
}
QLabel#PageSub {
    font-size: 13px;
    color: #8E98A8;
}
QPushButton#NavBtn {
    background-color: transparent;
    border: none;
    border-radius: 12px;
    padding: 12px 14px;
    text-align: left;
    color: #9CA3AF;
    font-size: 14px;
    font-weight: 600;
}
QPushButton#NavBtn:hover {
    background-color: #181D26;
    color: #F3F4F6;
}
QPushButton#NavBtn:checked {
    background-color: #162B1E;
    color: #1ED760;
    font-weight: 700;
}
QPushButton#BigGreen {
    background-color: #1ED760;
    border: none;
    border-radius: 22px;
    padding: 12px 26px;
    color: #06120A;
    font-size: 14px;
    font-weight: 800;
}
QPushButton#BigGreen:hover {
    background-color: #2EE46F;
}
QPushButton#BigGreen:disabled {
    background-color: #183623;
    color: #4D735A;
}
QPushButton#SoftBtn {
    background-color: #1B202A;
    border: 1px solid #2A3140;
    border-radius: 18px;
    padding: 8px 16px;
    color: #E5E7EB;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#SoftBtn:hover {
    background-color: #242B38;
}
QPushButton#IconBtn {
    background-color: #1B202A;
    border: none;
    border-radius: 8px;
    padding: 5px 9px;
    color: #E5E7EB;
    font-weight: 700;
}
QPushButton#IconBtn:hover {
    background-color: #273040;
}
QPushButton#DangerIcon {
    background-color: #29181B;
    border: none;
    border-radius: 8px;
    padding: 5px 9px;
    color: #FCA5A5;
    font-weight: 700;
}
QPushButton#DangerIcon:hover {
    background-color: #3D2025;
}
QLineEdit, QSpinBox, QComboBox, QTextEdit, QListWidget {
    background-color: #0C0F14;
    border: 1px solid #252C38;
    border-radius: 12px;
    padding: 10px 14px;
    color: #F9FAFB;
    font-size: 14px;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #1ED760;
}
QListWidget::item {
    padding: 8px 10px;
    border-radius: 8px;
}
QListWidget::item:hover {
    background-color: #171C24;
}
QTableWidget {
    background-color: #0F1217;
    alternate-background-color: #13171E;
    border: 1px solid #1E242E;
    border-radius: 14px;
    gridline-color: transparent;
    selection-background-color: #162B1E;
}
QHeaderView::section {
    background-color: #0F1217;
    color: #7D8797;
    border: none;
    border-bottom: 1px solid #1E242E;
    padding: 10px 8px;
    font-size: 12px;
    font-weight: 700;
}
QProgressBar {
    background-color: #161B23;
    border: none;
    border-radius: 3px;
    max-height: 5px;
}
QProgressBar::chunk {
    background-color: #1ED760;
    border-radius: 3px;
}
"""


class _Worker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, fn: Callable[..., Any]) -> None:
        super().__init__()
        self._fn = fn

    def run(self) -> None:
        try:
            result = self._fn(self.progress.emit)
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class _PurpleSparkline(QWidget):
    """Smooth gradient area chart inspired by the Midnight Purple dashboard statistics card."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(112)
        self.setMaximumHeight(124)
        self._values: list[float] = [0.42, 0.28, 0.74, 0.56, 0.88, 0.65]
        self._accent = QColor("#5B5CE6")
        self._highlight = QColor("#FFFFFF")

    def set_theme_accent(self, accent_hex: str) -> None:
        self._accent = QColor(accent_hex)
        self.update()

    def set_values(self, values: list[float]) -> None:
        if values:
            mx = max(values) or 1.0
            self._values = [max(0.12, min(1.0, float(v) / mx)) for v in values[:8]]
            if len(self._values) < 4:
                self._values = self._values + [0.35, 0.62, 0.48, 0.82][: 4 - len(self._values)]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        if w < 20 or h < 20:
            return
        pad_x, pad_top, pad_bot = 8.0, 14.0, 10.0
        n = len(self._values)
        step = (w - pad_x * 2) / max(1, n - 1)
        pts = [
            QPointF(pad_x + i * step, pad_top + (1.0 - v) * (h - pad_top - pad_bot))
            for i, v in enumerate(self._values)
        ]

        curve = QPainterPath(pts[0])
        for i in range(1, len(pts)):
            prev = pts[i - 1]
            cur = pts[i]
            mid_x = (prev.x() + cur.x()) * 0.5
            curve.cubicTo(QPointF(mid_x, prev.y()), QPointF(mid_x, cur.y()), cur)

        fill_path = QPainterPath(curve)
        fill_path.lineTo(QPointF(pts[-1].x(), h))
        fill_path.lineTo(QPointF(pts[0].x(), h))
        fill_path.closeSubpath()

        grad = QLinearGradient(0.0, pad_top, 0.0, h)
        top_c = QColor(self._accent)
        top_c.setAlpha(155)
        mid_c = QColor(self._accent)
        mid_c.setAlpha(55)
        bot_c = QColor(self._accent)
        bot_c.setAlpha(0)
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(0.65, mid_c)
        grad.setColorAt(1.0, bot_c)
        p.fillPath(fill_path, grad)

        pen = QPen(self._accent, 2.4)
        p.setPen(pen)
        p.drawPath(curve)

        # Highlight peak dot
        peak = min(pts, key=lambda pt: pt.y())
        dash_pen = QPen(QColor(255, 255, 255, 45), 1.0, Qt.PenStyle.DashLine)
        p.setPen(dash_pen)
        p.drawLine(peak, QPointF(peak.x(), h - 4))
        p.setPen(QPen(self._highlight, 2.0))
        p.setBrush(QColor("#FF5C8D"))
        p.drawEllipse(peak, 4.5, 4.5)


class PlaylistStudioWindow(QWidget):
    """Midnight Purple dashboard Playlist Studio for Ode (with 18 switchable themes)."""

    def __init__(
        self,
        settings: Settings | None = None,
        get_now_playing: Callable[[], tuple[str, str] | None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PlaylistStudio")
        self.setWindowTitle("Ode — Spotify Playlist Studio")
        self.resize(1220, 760)
        self.setStyleSheet(_STYLESHEET)

        self._settings = settings or shared_settings()
        self._current_theme_name = str(self._settings.get("uiTheme", "Nebulosa"))
        self._get_now_playing = get_now_playing
        self._auth: SpotifyAuth | None = None
        self._client: SpotifyClient | None = None
        self._user: SpotifyUser | None = None
        self._playlists: list[SpotifyPlaylist] = []
        self._devices: list[dict[str, Any]] = []
        self._selected_device_id = ""
        self._preview_tracks: list[SpotifyTrack] = []
        self._reserve_tracks: list[SpotifyTrack] = []
        self._dismissed_ids: set[str] = set()
        self._excluded_ids: set[str] = set()
        self._target_count = 30
        self._explicit_mode = ExplicitMode.ANY
        self._blacklist = BlacklistStore()
        self._presets = PresetStore()
        self._current_profile = "default"
        self._custom_cover_jpeg: bytes | None = None
        self._cover_template: str = "CD Jewel Case"
        self._cover_photo_path: str = ""
        self._cancel_requested = False
        self._active_workers: list[_Worker] = []
        self._library_index = LibraryIndex.load()
        self._last_library_result: LibraryQueryResult | None = None

        self._build_ui()
        self.apply_theme(self._current_theme_name)
        self._refresh_dashboard_widgets()
        self._init_auth_client()

    # ── Main Layout: Left Sidebar + Top Dashboard Bar + Pages ────────────────

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        root.addWidget(self._build_sidebar())

        right = QVBoxLayout()
        right.setSpacing(12)

        # Dashboard Top Bar (Search + Stats Pill + Theme + Account)
        top_bar = QFrame()
        top_bar.setObjectName("TopBarCard")
        tb_lay = QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(4, 2, 4, 2)
        tb_lay.setSpacing(10)

        self._global_search = QLineEdit()
        self._global_search.setPlaceholderText("🔍  Buscar artistas, canciones o playlists en tu biblioteca…")
        self._global_search.setMaximumWidth(460)
        self._global_search.returnPressed.connect(self._on_global_search)
        tb_lay.addWidget(self._global_search, stretch=1)

        tb_lay.addStretch()

        self._top_stats_pill = QLabel("🎵 0 playlists · 0 canciones")
        self._top_stats_pill.setObjectName("StatPill")
        tb_lay.addWidget(self._top_stats_pill)

        btn_theme = QPushButton("🎨 Tema")
        btn_theme.setObjectName("SoftBtn")
        btn_theme.clicked.connect(self._on_open_theme_menu)
        tb_lay.addWidget(btn_theme)
        self._top_theme_btn = btn_theme

        btn_sync_top = QPushButton("🔄")
        btn_sync_top.setObjectName("IconBtn")
        btn_sync_top.setToolTip("Leer/sincronizar playlists de Spotify")
        btn_sync_top.clicked.connect(self._on_index_library_clicked)
        tb_lay.addWidget(btn_sync_top)

        self._top_user_btn = QPushButton("○ Conectar")
        self._top_user_btn.setObjectName("SoftBtn")
        self._top_user_btn.clicked.connect(self._on_connect_clicked)
        tb_lay.addWidget(self._top_user_btn)

        right.addWidget(top_bar)

        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_discover_page())   # 0
        self._pages.addWidget(self._build_combine_page())    # 1
        self._pages.addWidget(self._build_paste_page())      # 2
        self._pages.addWidget(self._build_results_page())    # 3
        self._pages.addWidget(self._build_library_qa_page()) # 4
        right.addWidget(self._pages, stretch=1)

        # Minimal bottom status bar
        s_row = QHBoxLayout()
        self._status_label = QLabel("Listo.")
        self._status_label.setStyleSheet("color: #8B90B2; font-size: 12px;")
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 0)
        self._progress_bar.setFixedWidth(140)
        self._progress_bar.setVisible(False)
        self._cancel_btn = QPushButton("Cancelar")
        self._cancel_btn.setObjectName("DangerIcon")
        self._cancel_btn.setVisible(False)
        self._cancel_btn.clicked.connect(self._on_cancel_task)
        s_row.addWidget(self._status_label, stretch=1)
        s_row.addWidget(self._progress_bar)
        s_row.addWidget(self._cancel_btn)
        right.addLayout(s_row)

        root.addLayout(right, stretch=1)

    def _build_sidebar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("Sidebar")
        bar.setFixedWidth(212)
        lay = QVBoxLayout(bar)
        lay.setContentsMargins(12, 16, 12, 14)
        lay.setSpacing(6)

        brand = QLabel("✦  Ode Studio")
        brand.setObjectName("BrandTitle")
        brand.setContentsMargins(8, 2, 8, 4)
        lay.addWidget(brand)

        self._user_badge = QLabel("○ Sin conectar")
        self._user_badge.setStyleSheet("color: #8B90B2; font-size: 12px; font-weight: 700; padding: 2px 10px 6px 10px;")
        lay.addWidget(self._user_badge)

        self._connect_btn = QPushButton("Conectar Spotify")
        self._connect_btn.setObjectName("BigGreen")
        self._connect_btn.clicked.connect(self._on_connect_clicked)
        lay.addWidget(self._connect_btn)
        lay.addSpacing(8)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        self._nav_discover = self._make_nav_btn("✨  Descubrir", 0)
        self._nav_combine = self._make_nav_btn("🔀  Combinar", 1)
        self._nav_paste = self._make_nav_btn("📋  Pegar Lista", 2)
        self._nav_results = self._make_nav_btn("🎵  Mi Lista (0)", 3)
        self._nav_library = self._make_nav_btn("💬  Biblioteca", 4)
        self._nav_discover.setChecked(True)

        for b in (self._nav_discover, self._nav_combine, self._nav_paste, self._nav_results, self._nav_library):
            lay.addWidget(b)

        lay.addStretch()

        btn_rules = QPushButton("🚫  Exclusiones y Filtros")
        btn_rules.setObjectName("NavBtn")
        btn_rules.clicked.connect(self._on_open_rules_dialog)
        lay.addWidget(btn_rules)

        btn_account = QPushButton("⚙  Cuenta y Opciones")
        btn_account.setObjectName("NavBtn")
        btn_account.clicked.connect(self._on_open_account_dialog)
        lay.addWidget(btn_account)

        return bar

    def _make_nav_btn(self, label: str, page_index: int) -> QPushButton:
        btn = QPushButton(label)
        btn.setObjectName("NavBtn")
        btn.setCheckable(True)
        btn.clicked.connect(lambda: self._pages.setCurrentIndex(page_index))
        self._nav_group.addButton(btn, page_index)
        return btn

    # ── Page 0: Descubrir (Midnight Purple 2-Column Dashboard) ───────────────

    def _build_discover_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        outer = QHBoxLayout(page)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(14)

        # Left Main Column: Hero Generator Card + Top Collections (Playlists)
        left_col = QVBoxLayout()
        left_col.setSpacing(14)

        hero = QFrame()
        hero.setObjectName("HeroCard")
        hero_lay = QHBoxLayout(hero)
        hero_lay.setContentsMargins(18, 18, 18, 18)
        hero_lay.setSpacing(18)

        # Decorative purple-indigo artwork tile (like Reference Image 2 featured card)
        art_tile = QFrame()
        art_tile.setFixedSize(196, 196)
        art_tile.setStyleSheet(
            "QFrame { border-radius: 16px; "
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            "stop:0 #2E3192, stop:0.45 #5B5CE6, stop:1 #9D4EDD); }"
        )
        art_lay = QVBoxLayout(art_tile)
        art_lay.setContentsMargins(14, 14, 14, 14)
        art_badge = QLabel("✦ ODE STUDIO")
        art_badge.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 10px; font-weight: 800; letter-spacing: 1px;")
        art_lay.addWidget(art_badge)
        art_lay.addStretch()
        art_big = QLabel("Descubre\nTu Próximo\nMix")
        art_big.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: 800;")
        art_lay.addWidget(art_big)
        self._hero_pill = QLabel("30 canciones · Anti-clonado")
        self._hero_pill.setStyleSheet(
            "background-color: rgba(14,16,25,0.65); color: #F3F4FA; "
            "border-radius: 10px; padding: 5px 10px; font-size: 11px; font-weight: 700;"
        )
        art_lay.addWidget(self._hero_pill)
        hero_lay.addWidget(art_tile)

        # Right side of Hero Card: Seed input + mode buttons + giant CTA
        c_lay = QVBoxLayout()
        c_lay.setSpacing(10)

        t = QLabel("Descubrir música nueva")
        t.setObjectName("PageTitle")
        sub = QLabel("Escribe artistas, canciones o vibra — o déjalo vacío para modo Random.")
        sub.setObjectName("PageSub")
        sub.setWordWrap(True)
        c_lay.addWidget(t)
        c_lay.addWidget(sub)

        self._seed_input = QLineEdit()
        self._seed_input.setPlaceholderText("Ej: Joji, Radiohead, chill late night… (vacío = Random)")
        self._seed_input.returnPressed.connect(self._on_generate_clicked)
        c_lay.addWidget(self._seed_input)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        btn_now = QPushButton("🎵 Lo que suena")
        btn_now.setObjectName("SoftBtn")
        btn_now.clicked.connect(self._on_use_now_playing)

        self._deep_cuts_btn = QPushButton("💿 Deep Cuts")
        self._deep_cuts_btn.setObjectName("SoftBtn")
        self._deep_cuts_btn.setEnabled(False)
        self._deep_cuts_btn.clicked.connect(self._on_deep_cuts_clicked)

        self._radar_btn = QPushButton("🆕 Estrenos 90d")
        self._radar_btn.setObjectName("SoftBtn")
        self._radar_btn.setEnabled(False)
        self._radar_btn.clicked.connect(self._on_radar_clicked)

        chips.addWidget(btn_now)
        chips.addWidget(self._deep_cuts_btn)
        chips.addWidget(self._radar_btn)
        chips.addStretch()
        c_lay.addLayout(chips)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        bottom.addWidget(QLabel("Canciones:"))
        self._count_spin = QSpinBox()
        self._count_spin.setRange(5, 1500)
        self._count_spin.setValue(30)
        self._count_spin.setFixedWidth(86)
        self._count_spin.valueChanged.connect(
            lambda v: self._hero_pill.setText(f"{v} canciones · Anti-clonado")
        )
        bottom.addWidget(self._count_spin)
        bottom.addStretch()

        self._generate_btn = QPushButton("✨  Generar Playlist")
        self._generate_btn.setObjectName("BigGreen")
        self._generate_btn.setEnabled(False)
        self._generate_btn.clicked.connect(self._on_generate_clicked)
        bottom.addWidget(self._generate_btn)
        c_lay.addLayout(bottom)

        hero_lay.addLayout(c_lay, stretch=1)
        left_col.addWidget(hero)

        # Bottom Section: Top Collections (Your Playlists Grid)
        col_hdr = QHBoxLayout()
        col_title = QLabel("Tus Playlists")
        col_title.setObjectName("PageTitle")
        btn_see_all = QPushButton("Ver Biblioteca →")
        btn_see_all.setObjectName("MiniSoftBtn")
        btn_see_all.clicked.connect(lambda: (self._nav_library.setChecked(True), self._pages.setCurrentIndex(4)))
        col_hdr.addWidget(col_title)
        col_hdr.addStretch()
        col_hdr.addWidget(btn_see_all)
        left_col.addLayout(col_hdr)

        self._collections_container = QWidget()
        self._collections_grid = QGridLayout(self._collections_container)
        self._collections_grid.setContentsMargins(0, 0, 0, 0)
        self._collections_grid.setSpacing(12)
        left_col.addWidget(self._collections_container)
        left_col.addStretch()

        outer.addLayout(left_col, stretch=2)

        # Right Side Column: Top Artistas + Statistics Chart Card (matching Reference Image 2)
        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        # Top Artistas Card
        artists_card = QFrame()
        artists_card.setObjectName("HeroCard")
        ac_lay = QVBoxLayout(artists_card)
        ac_lay.setContentsMargins(16, 14, 16, 14)
        ac_lay.setSpacing(10)
        ac_hdr = QHBoxLayout()
        ac_title = QLabel("Top Artistas")
        ac_title.setObjectName("SectionTitle")
        ac_all = QPushButton("Ver todos")
        ac_all.setObjectName("MiniSoftBtn")
        ac_all.clicked.connect(
            lambda: (self._nav_library.setChecked(True), self._pages.setCurrentIndex(4), self._run_library_query("¿Qué artistas tengo?"))
        )
        ac_hdr.addWidget(ac_title)
        ac_hdr.addStretch()
        ac_hdr.addWidget(ac_all)
        ac_lay.addLayout(ac_hdr)

        self._top_artists_lay = QVBoxLayout()
        self._top_artists_lay.setSpacing(8)
        ac_lay.addLayout(self._top_artists_lay)
        right_col.addWidget(artists_card)

        # Statistics Card with Purple Area Sparkline + 3 Stat Rows
        stats_card = QFrame()
        stats_card.setObjectName("HeroCard")
        sc_lay = QVBoxLayout(stats_card)
        sc_lay.setContentsMargins(16, 14, 16, 14)
        sc_lay.setSpacing(10)
        sc_title = QLabel("Estadísticas")
        sc_title.setObjectName("SectionTitle")
        sc_lay.addWidget(sc_title)

        self._sparkline = _PurpleSparkline()
        sc_lay.addWidget(self._sparkline)

        self._stat_pls_val = self._add_stat_row(sc_lay, "Playlists Indexadas", "0")
        self._stat_tracks_val = self._add_stat_row(sc_lay, "Total Canciones", "0")
        self._stat_artists_val = self._add_stat_row(sc_lay, "Artistas Únicos", "0")
        right_col.addWidget(stats_card)
        right_col.addStretch()

        outer.addLayout(right_col, stretch=1)
        scroll.setWidget(page)
        return scroll

    def _add_stat_row(self, parent_lay: QVBoxLayout, label: str, initial: str) -> QLabel:
        row = QFrame()
        row.setObjectName("StatRowCard")
        hl = QHBoxLayout(row)
        hl.setContentsMargins(12, 8, 12, 8)
        l = QLabel(label)
        l.setObjectName("PageSub")
        v = QLabel(initial)
        v.setStyleSheet("font-weight: 800; font-size: 13px;")
        hl.addWidget(l)
        hl.addStretch()
        hl.addWidget(v)
        parent_lay.addWidget(row)
        return v

    def _on_global_search(self) -> None:
        q = self._global_search.text().strip()
        if not q:
            return
        self._nav_library.setChecked(True)
        self._pages.setCurrentIndex(4)
        self._run_library_query(q)

    def _on_open_theme_menu(self) -> None:
        menu = QMenu(self)
        categories = (
            ("Oscuros", "🌑  Oscuros (20)"),
            ("Claros", "☀️  Claros (5)"),
            ("Pastel suave", "🌸  Pastel suave (10)"),
        )
        for cat_key, cat_label in categories:
            sub = menu.addMenu(cat_label)
            for tname, th in UI_THEMES.items():
                if th.category != cat_key:
                    continue
                act = QAction(tname, sub, checkable=True)
                act.setChecked(tname == self._current_theme_name)
                act.triggered.connect(lambda _=False, n=tname: self._select_studio_theme(n))
                sub.addAction(act)
        menu.exec(self._top_theme_btn.mapToGlobal(self._top_theme_btn.rect().bottomLeft()))

    def _select_studio_theme(self, theme_name: str) -> None:
        self._settings.set("uiTheme", theme_name)
        self.apply_theme(theme_name)
        self._set_status(f"Tema aplicado: {theme_name}")

    def _refresh_dashboard_widgets(self) -> None:
        idx = self._library_index
        pl_count = len(idx.playlists) if idx.playlists else len(self._playlists)
        track_count = idx.total_tracks if idx.playlists else sum(p.track_count for p in self._playlists)
        artist_count = idx.unique_artist_count if idx.playlists else 0

        self._top_stats_pill.setText(f"🎵 {pl_count} playlists · {track_count} canciones")
        self._stat_pls_val.setText(str(pl_count))
        self._stat_tracks_val.setText(str(track_count))
        self._stat_artists_val.setText(str(artist_count))

        # Update sparkline with top playlist sizes
        if idx.playlists:
            sizes = sorted((len(p.tracks) for p in idx.playlists), reverse=True)[:7]
            if sizes:
                self._sparkline.set_values([float(s) for s in reversed(sizes)])

        # Rebuild Top Artists rows
        while self._top_artists_lay.count():
            item = self._top_artists_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if idx.playlists:
            res = query_library("¿Qué artistas tengo?", idx)
            top5 = res.artists[:5]
        else:
            top5 = []

        if not top5:
            empty = QLabel("Pulsa 🔄 arriba para leer tus playlists y ver tu Top Artistas.")
            empty.setObjectName("PageSub")
            empty.setWordWrap(True)
            self._top_artists_lay.addWidget(empty)
        else:
            for rank, a in enumerate(top5, start=1):
                rw = QWidget()
                rl = QHBoxLayout(rw)
                rl.setContentsMargins(2, 2, 2, 2)
                rl.setSpacing(8)
                num = QLabel(str(rank))
                num.setFixedWidth(16)
                num.setObjectName("PageSub")
                col = QVBoxLayout()
                col.setSpacing(0)
                nm = QLabel(a.artist)
                nm.setStyleSheet("font-weight: 700; font-size: 13px;")
                cnt = QLabel(f"{a.track_count} canciones")
                cnt.setObjectName("PageSub")
                col.addWidget(nm)
                col.addWidget(cnt)
                btn = QPushButton("Explorar")
                btn.setObjectName("MiniAccentBtn" if rank == 1 else "MiniSoftBtn")
                btn.clicked.connect(lambda _=False, name=a.artist: self._quick_seed_artist(name))
                rl.addWidget(num)
                rl.addLayout(col, stretch=1)
                rl.addWidget(btn)
                self._top_artists_lay.addWidget(rw)

        # Rebuild Top Collections (Playlists) grid (up to 4 cards)
        while self._collections_grid.count():
            item = self._collections_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        card_gradients = [
            "stop:0 #3B2667, stop:1 #BC78EC",
            "stop:0 #2B5876, stop:1 #4E4376",
            "stop:0 #1D2671, stop:1 #C33764",
            "stop:0 #141E30, stop:1 #5B5CE6",
        ]
        source_pls = (
            [(p.name, len(p.tracks)) for p in sorted(idx.playlists, key=lambda x: -len(x.tracks))[:4]]
            if idx.playlists
            else [(p.name, p.track_count) for p in self._playlists[:4]]
        )
        if not source_pls:
            placeholder = QLabel("Conecta Spotify para ver tus playlists destacadas aquí.")
            placeholder.setObjectName("PageSub")
            self._collections_grid.addWidget(placeholder, 0, 0)
        else:
            for i, (pname, tcnt) in enumerate(source_pls):
                card = QFrame()
                card.setObjectName("CollectionCard")
                cl = QVBoxLayout(card)
                cl.setContentsMargins(10, 10, 10, 10)
                cl.setSpacing(8)
                cover = QFrame()
                cover.setFixedHeight(86)
                cover.setStyleSheet(
                    f"QFrame {{ border-radius: 12px; background: qlineargradient(x1:0, y1:0, x2:1, y2:1, {card_gradients[i % len(card_gradients)]}); }}"
                )
                cv_lay = QVBoxLayout(cover)
                cv_lay.addStretch()
                cv_tag = QLabel(f"#{i + 1:02d}")
                cv_tag.setStyleSheet("color: rgba(255,255,255,0.8); font-weight: 800; font-size: 11px;")
                cv_lay.addWidget(cv_tag)
                cl.addWidget(cover)

                title_lbl = QLabel(pname)
                title_lbl.setStyleSheet("font-weight: 700; font-size: 13px;")
                title_lbl.setWordWrap(False)
                cl.addWidget(title_lbl)

                foot = QHBoxLayout()
                cnt_lbl = QLabel(f"{tcnt} canciones")
                cnt_lbl.setObjectName("PageSub")
                open_btn = QPushButton("Abrir")
                open_btn.setObjectName("MiniSoftBtn")
                open_btn.clicked.connect(
                    lambda _=False, n=pname: (
                        self._nav_library.setChecked(True),
                        self._pages.setCurrentIndex(4),
                        self._run_library_query(f"en la playlist {n}"),
                    )
                )
                foot.addWidget(cnt_lbl)
                foot.addStretch()
                foot.addWidget(open_btn)
                cl.addLayout(foot)
                self._collections_grid.addWidget(card, 0, i)

    def _quick_seed_artist(self, artist_name: str) -> None:
        self._seed_input.setText(artist_name)
        if self._client and self._generate_btn.isEnabled():
            self._on_generate_clicked()
        else:
            self._nav_library.setChecked(True)
            self._pages.setCurrentIndex(4)
            self._run_library_query(f"Canciones de {artist_name}")

    # ── Page 1: Combinar Playlists ───────────────────────────────────────────

    def _build_combine_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        t = QLabel("Combinar tus playlists")
        t.setObjectName("PageTitle")
        sub = QLabel("Marca las playlists que quieres juntar. Ode elimina todas las repetidas automáticamente.")
        sub.setObjectName("PageSub")
        lay.addWidget(t)
        lay.addWidget(sub)

        self._combine_search = QLineEdit()
        self._combine_search.setPlaceholderText("🔍 Buscar playlist...")
        self._combine_search.textChanged.connect(lambda q: self._filter_list(self._combine_list, q))
        lay.addWidget(self._combine_search)

        self._combine_list = QListWidget()
        lay.addWidget(self._combine_list, stretch=1)

        opts = QHBoxLayout()
        self._set_op_combo = QComboBox()
        self._set_op_combo.addItem("Juntar todas (Unión)", "union")
        self._set_op_combo.addItem("Solo canciones en común", "intersection")
        self._set_op_combo.addItem("1ª playlist menos el resto", "difference")
        self._combine_count_spin = QSpinBox()
        self._combine_count_spin.setRange(5, 1500)
        self._combine_count_spin.setValue(30)
        self._combine_count_spin.setPrefix("Máx: ")
        self._combine_count_spin.setFixedWidth(115)
        self._combine_count_spin.valueChanged.connect(self._count_spin.setValue)
        self._count_spin.valueChanged.connect(self._combine_count_spin.setValue)
        self._combine_shuffle_chk = QCheckBox("Mezclar")
        self._combine_interleave_chk = QCheckBox("Espaciar artistas")

        self._combine_btn = QPushButton("🔀  Combinar ahora")
        self._combine_btn.setObjectName("BigGreen")
        self._combine_btn.setEnabled(False)
        self._combine_btn.clicked.connect(self._on_combine_clicked)

        opts.addWidget(self._set_op_combo)
        opts.addWidget(self._combine_count_spin)
        opts.addWidget(self._combine_shuffle_chk)
        opts.addWidget(self._combine_interleave_chk)
        opts.addStretch()
        opts.addWidget(self._combine_btn)
        lay.addLayout(opts)
        return page

    # ── Page 2: Pegar Lista / Setlist ────────────────────────────────────────

    def _build_paste_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        t = QLabel("Pegar lista de canciones")
        t.setObjectName("PageTitle")
        sub = QLabel("Pega un setlist, lista de Reddit o canciones (una por línea) y Ode las busca en Spotify.")
        sub.setObjectName("PageSub")
        lay.addWidget(t)
        lay.addWidget(sub)

        self._paste_editor = QTextEdit()
        self._paste_editor.setPlaceholderText("1. Joji - SLOW DANCING IN THE DARK\n2. Radiohead - Weird Fishes\n3. Frank Ocean - Nights")
        lay.addWidget(self._paste_editor, stretch=1)

        row = QHBoxLayout()
        btn_imp = QPushButton("📥 Importar archivo (JSON / CSV / M3U8)")
        btn_imp.setObjectName("SoftBtn")
        btn_imp.clicked.connect(self._on_import_file)
        self._resolve_btn = QPushButton("🔍  Buscar en Spotify")
        self._resolve_btn.setObjectName("BigGreen")
        self._resolve_btn.setEnabled(False)
        self._resolve_btn.clicked.connect(self._on_resolve_pasted_text)
        row.addWidget(btn_imp)
        row.addStretch()
        row.addWidget(self._resolve_btn)
        lay.addLayout(row)
        return page

    # ── Page 3: Mi Lista (Vista Previa + Guardar) ────────────────────────────

    def _build_results_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        self._results_title = QLabel("Mi Lista")
        self._results_title.setObjectName("PageTitle")
        self._results_sub = QLabel("Todavía no has generado canciones.")
        self._results_sub.setObjectName("PageSub")

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_col.addWidget(self._results_title)
        title_col.addWidget(self._results_sub)

        btn_interleave = QPushButton("Espaciar artistas")
        btn_interleave.setObjectName("SoftBtn")
        btn_interleave.clicked.connect(self._on_interleave_preview)

        self._more_btn = QPushButton("Más ▾")
        self._more_btn.setObjectName("SoftBtn")
        self._more_btn.clicked.connect(self._on_open_tools_menu)

        hdr.addLayout(title_col, stretch=1)
        hdr.addWidget(btn_interleave)
        hdr.addWidget(self._more_btn)
        lay.addLayout(hdr)

        self._table = QTableWidget(0, 5)
        self._table.setAlternatingRowColors(True)
        self._table.setHorizontalHeaderLabels(["Canción", "Artista", "Álbum", "Duración", ""])
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(42)
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._on_table_context_menu)
        th = self._table.horizontalHeader()
        th.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        th.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        th.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        th.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        th.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        lay.addWidget(self._table, stretch=1)

        # Clean Save Bar
        save_card = QFrame()
        save_card.setObjectName("HeroCard")
        s_lay = QHBoxLayout(save_card)
        s_lay.setContentsMargins(14, 12, 14, 12)
        s_lay.setSpacing(10)

        self._export_mode_combo = QComboBox()
        self._export_mode_combo.addItem("Nueva playlist", "create")
        self._export_mode_combo.addItem("Anexar a existente", "append")
        self._export_mode_combo.addItem("Sincronizar (Diff)", "sync")
        self._export_mode_combo.currentIndexChanged.connect(self._on_export_mode_changed)

        self._playlist_name_input = QLineEdit()
        self._playlist_name_input.setPlaceholderText("Nombre para tu playlist...")

        self._target_playlist_combo = QComboBox()
        self._target_playlist_combo.setVisible(False)

        self._upload_cover_chk = QCheckBox("Portada")
        btn_design_cover = QPushButton("🎨 Diseñar")
        btn_design_cover.setObjectName("SoftBtn")
        btn_design_cover.clicked.connect(self._on_open_cover_studio)
        self._dry_run_chk = QCheckBox("Simular")

        self._export_btn = QPushButton("Guardar en Spotify")
        self._export_btn.setObjectName("BigGreen")
        self._export_btn.setEnabled(False)
        self._export_btn.clicked.connect(self._on_export_clicked)

        s_lay.addWidget(self._export_mode_combo)
        s_lay.addWidget(self._playlist_name_input, stretch=1)
        s_lay.addWidget(self._target_playlist_combo, stretch=1)
        s_lay.addWidget(self._upload_cover_chk)
        s_lay.addWidget(btn_design_cover)
        s_lay.addWidget(self._dry_run_chk)
        s_lay.addWidget(self._export_btn)
        lay.addWidget(save_card)
        return page

    # ── Secondary Dialogs (Exclusions/Filters, Account, Tools) ───────────────

    def _on_open_rules_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Exclusiones y Filtros")
        dlg.resize(480, 500)
        dlg.setStyleSheet(_STYLESHEET)
        lay = QVBoxLayout(dlg)
        lay.setSpacing(12)

        lbl = QLabel("🚫 Evitar canciones que ya estén en estas playlists:")
        lbl.setStyleSheet("font-weight: 700; color: #FCA5A5;")
        lay.addWidget(lbl)

        search = QLineEdit()
        search.setPlaceholderText("🔍 Buscar playlist...")
        lst = QListWidget()
        for pl in self._playlists:
            it = QListWidgetItem(f"{pl.name} ({pl.track_count})")
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if pl.id in self._excluded_ids else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, pl.id)
            lst.addItem(it)
        search.textChanged.connect(lambda q: self._filter_list(lst, q))
        lay.addWidget(search)
        lay.addWidget(lst, stretch=1)

        exp_row = QHBoxLayout()
        exp_row.addWidget(QLabel("Contenido explícito:"))
        exp_combo = QComboBox()
        exp_combo.addItem("Indistinto", ExplicitMode.ANY)
        exp_combo.addItem("Sin explícitas", ExplicitMode.EXCLUDE)
        exp_combo.addItem("Solo explícitas", ExplicitMode.ALLOW_ONLY)
        exp_combo.setCurrentIndex(exp_combo.findData(self._explicit_mode))
        exp_row.addWidget(exp_combo, stretch=1)
        lay.addLayout(exp_row)

        btns = QHBoxLayout()
        btn_clear = QPushButton("Limpiar todo")
        btn_clear.setObjectName("SoftBtn")
        btn_clear.clicked.connect(
            lambda: [lst.item(i).setCheckState(Qt.CheckState.Unchecked) for i in range(lst.count())]
        )
        btn_ok = QPushButton("Guardar")
        btn_ok.setObjectName("BigGreen")

        def _save() -> None:
            self._excluded_ids = {
                str(lst.item(i).data(Qt.ItemDataRole.UserRole))
                for i in range(lst.count())
                if lst.item(i).checkState() == Qt.CheckState.Checked
            }
            self._explicit_mode = exp_combo.currentData()
            self._set_status(f"Filtros guardados ({len(self._excluded_ids)} playlists excluidas).")
            dlg.accept()

        btn_ok.clicked.connect(_save)
        btns.addWidget(btn_clear)
        btns.addStretch()
        btns.addWidget(btn_ok)
        lay.addLayout(btns)
        dlg.exec()

    def _on_open_account_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Cuenta y Opciones")
        dlg.resize(460, 260)
        dlg.setStyleSheet(_STYLESHEET)
        lay = QVBoxLayout(dlg)
        lay.setSpacing(12)

        form = QFormLayout()
        prof_row = QHBoxLayout()
        prof_combo = QComboBox()
        for p in list_profiles():
            prof_combo.addItem(p, p)
        idx = prof_combo.findData(self._current_profile)
        if idx >= 0:
            prof_combo.setCurrentIndex(idx)
        btn_new = QPushButton("+ Perfil")
        btn_new.setObjectName("SoftBtn")

        def _add() -> None:
            name, ok = QInputDialog.getText(dlg, "Nuevo Perfil", "Nombre:")
            if ok and name.strip():
                clean = "".join(c for c in name.strip().lower() if c.isalnum() or c in ("-", "_"))
                if clean and prof_combo.findData(clean) < 0:
                    prof_combo.addItem(clean, clean)
                if clean:
                    prof_combo.setCurrentIndex(prof_combo.findData(clean))

        btn_new.clicked.connect(_add)
        prof_row.addWidget(prof_combo, stretch=1)
        prof_row.addWidget(btn_new)

        cid_edit = QLineEdit(self._settings.spotify_client_id)
        cid_edit.setPlaceholderText("Spotify Client ID")
        form.addRow("Perfil:", prof_row)
        form.addRow("Client ID:", cid_edit)
        lay.addLayout(form)

        btns = QHBoxLayout()
        btn_bl = QPushButton("Lista Negra")
        btn_bl.setObjectName("SoftBtn")
        btn_bl.clicked.connect(lambda: (dlg.accept(), self._on_open_blacklist_manager()))
        btn_out = QPushButton("Cerrar sesión")
        btn_out.setObjectName("DangerIcon")
        btn_out.setEnabled(bool(self._user))
        btn_out.clicked.connect(lambda: (self._on_logout_clicked(), dlg.accept()))
        btn_save = QPushButton("Guardar")
        btn_save.setObjectName("BigGreen")

        def _apply() -> None:
            self._settings.set("spotifyClientId", cid_edit.text().strip())
            self._current_profile = str(prof_combo.currentData() or "default")
            self._init_auth_client()
            dlg.accept()

        btn_save.clicked.connect(_apply)
        btns.addWidget(btn_bl)
        btns.addWidget(btn_out)
        btns.addStretch()
        btns.addWidget(btn_save)
        lay.addLayout(btns)
        dlg.exec()

    def _on_open_tools_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("🎙 Pre-cachear letras (LRCLIB)").triggered.connect(self._on_precache_lyrics)
        menu.addAction("📤 Exportar a archivo (JSON / CSV / M3U8)").triggered.connect(self._on_export_file)
        menu.addAction("💾 Guardar como Preset").triggered.connect(self._on_save_preset)
        menu.addSeparator()
        dev_menu = menu.addMenu("🔊 Dispositivo Spotify Connect")
        act_auto = QAction("Automático", dev_menu, checkable=True)
        act_auto.setChecked(self._selected_device_id == "")
        act_auto.triggered.connect(lambda: setattr(self, "_selected_device_id", ""))
        dev_menu.addAction(act_auto)
        for dev in self._devices:
            did = str(dev.get("id") or "")
            if did:
                act = QAction(str(dev.get("name") or "Dispositivo"), dev_menu, checkable=True)
                act.setChecked(self._selected_device_id == did)
                act.triggered.connect(lambda _=False, d=did: setattr(self, "_selected_device_id", d))
                dev_menu.addAction(act)
        menu.exec(self._more_btn.mapToGlobal(self._more_btn.rect().bottomLeft()))

    def _on_table_context_menu(self, pos) -> None:
        row = self._table.rowAt(pos.y())
        if not (0 <= row < len(self._preview_tracks)):
            return
        track = self._preview_tracks[row]
        menu = QMenu(self)
        menu.addAction("▶ Reproducir").triggered.connect(lambda: self._play_preview_track(track.uri, track.name))
        menu.addAction("+ Añadir a la cola").triggered.connect(lambda: self._queue_preview_track(track.uri, track.name))
        menu.addSeparator()
        menu.addAction("🚫 Lista Negra permanente").triggered.connect(lambda: self._blacklist_track(row))
        menu.exec(self._table.viewport().mapToGlobal(pos))

    # ── Core Logic & Async ───────────────────────────────────────────────────

    @staticmethod
    def _filter_list(widget: QListWidget, query: str) -> None:
        needle = query.strip().lower()
        for i in range(widget.count()):
            it = widget.item(i)
            it.setHidden(bool(needle) and needle not in it.text().lower())

    def _init_auth_client(self) -> None:
        cid = self._settings.spotify_client_id
        self._auth = SpotifyAuth(client_id=cid, redirect_uri=self._settings.spotify_redirect_uri, profile=self._current_profile)
        self._client = SpotifyClient(self._auth)
        if self._auth.is_authenticated and cid:
            self._load_user_context()
        else:
            self._set_disconnected_state()

    def _set_disconnected_state(self) -> None:
        self._user = None
        self._playlists = []
        self._combine_list.clear()
        self._user_badge.setText(f"○ Desconectado ({self._current_profile})")
        self._user_badge.setStyleSheet("color: #8B90B2; font-size: 12px; font-weight: 700; padding: 2px 10px 6px 10px;")
        self._top_user_btn.setText("○ Conectar")
        self._connect_btn.setVisible(True)
        self._connect_btn.setEnabled(True)
        for b in (self._generate_btn, self._combine_btn, self._resolve_btn, self._deep_cuts_btn, self._radar_btn):
            b.setEnabled(False)
        self._sync_export_button()
        self._refresh_dashboard_widgets()

    def _run_async(self, fn: Callable[..., Any], on_ok: Callable[[Any], None], on_err: Callable[[str], None] | None = None) -> None:
        self._cancel_requested = False
        self._progress_bar.setVisible(True)
        self._cancel_btn.setVisible(True)
        worker = _Worker(fn)
        worker.progress.connect(self._set_status)
        worker.finished_ok.connect(on_ok)
        worker.failed.connect(on_err or self._on_error)

        def _cleanup() -> None:
            if worker in self._active_workers:
                self._active_workers.remove(worker)
            if not self._active_workers:
                self._progress_bar.setVisible(False)
                self._cancel_btn.setVisible(False)

        worker.finished.connect(_cleanup)
        self._active_workers.append(worker)
        worker.start()

    def _on_cancel_task(self) -> None:
        self._cancel_requested = True
        self._set_status("Cancelando...")

    def _on_connect_clicked(self) -> None:
        if not self._auth or not self._auth.client_id:
            self._on_open_account_dialog()
            if not self._auth or not self._auth.client_id:
                return
        self._connect_btn.setEnabled(False)
        self._set_status("Abriendo navegador para autorizar Spotify...")
        self._run_async(
            lambda emit: (self._auth.login(), emit("Cargando tus playlists...")),  # type: ignore[union-attr]
            lambda _: self._load_user_context(),
            lambda msg: (self._connect_btn.setEnabled(True), self._on_error(msg)),
        )

    def _on_logout_clicked(self) -> None:
        if self._auth:
            self._auth.logout()
        self._set_disconnected_state()
        self._set_status("Sesión cerrada.")

    def _load_user_context(self) -> None:
        if not self._client or not self._auth or not self._auth.is_authenticated:
            return
        self._set_status("Cargando tus playlists...")

        def _fetch(emit: Callable[[str], None]):
            assert self._client is not None
            user = self._client.get_current_user()
            pls = self._client.get_user_playlists()
            try:
                devs = self._client.get_devices()
            except Exception:
                devs = []
            return user, pls, devs

        def _done(res) -> None:
            user, pls, devs = res
            self._user, self._playlists, self._devices = user, pls, devs
            self._user_badge.setText(f"● {user.display_name}")
            self._user_badge.setStyleSheet("color: #7071F5; font-size: 13px; font-weight: 700; padding: 2px 10px 6px 10px;")
            self._top_user_btn.setText(f"● {user.display_name}")
            self._connect_btn.setVisible(False)
            for b in (self._generate_btn, self._combine_btn, self._resolve_btn, self._deep_cuts_btn, self._radar_btn):
                b.setEnabled(True)
            self._combine_list.clear()
            self._target_playlist_combo.clear()
            for pl in pls:
                label = f"{pl.name}  ·  {pl.track_count} canciones"
                it = QListWidgetItem(label)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Unchecked)
                it.setData(Qt.ItemDataRole.UserRole, pl.id)
                self._combine_list.addItem(it)
                self._target_playlist_combo.addItem(f"{pl.name} ({pl.track_count})", pl.id)
            self._sync_export_button()
            self._refresh_dashboard_widgets()
            self._set_status(f"Listo · {len(pls)} playlists cargadas.")

        self._run_async(_fetch, _done)

    def _on_use_now_playing(self) -> None:
        now = self._get_now_playing() if self._get_now_playing else None
        if not now or not (now[0] or now[1]):
            self._set_status("No hay ninguna canción sonando ahora.")
            return
        seed = f"{now[1]} {now[0]}".strip()
        cur = self._seed_input.text().strip()
        self._seed_input.setText(f"{cur}, {seed}" if cur else seed)

    def _on_generate_clicked(self) -> None:
        if not self._client:
            return
        tokens = parse_csv_tokens(self._seed_input.text())
        req = SeedRequest(
            queries=tokens,
            excluded_playlist_ids=tuple(self._excluded_ids),
            dismissed_ids=tuple(self._dismissed_ids),
            filter_config=FilterConfig(target_count=self._count_spin.value(), explicit_mode=self._explicit_mode),
        )
        self._generate_btn.setEnabled(False)
        self._run_async(
            lambda emit: generate_playlist_proposal(self._client, req, on_progress=emit),  # type: ignore[arg-type]
            lambda b: (self._generate_btn.setEnabled(True), self._show_results(b, "Generada")),
            lambda m: (self._generate_btn.setEnabled(True), self._on_error(m)),
        )

    def _on_deep_cuts_clicked(self) -> None:
        if not self._client:
            return
        artists = parse_csv_tokens(self._seed_input.text())
        if not artists:
            QMessageBox.information(self, "Escribe un artista", "Escribe al menos un artista arriba para explorar sus Deep Cuts.")
            return
        cfg = FilterConfig(target_count=self._count_spin.value(), explicit_mode=self._explicit_mode)
        excl = tuple(self._excluded_ids)
        dism = tuple(self._dismissed_ids)

        def _run(emit):
            assert self._client is not None
            raw = discover_deep_cuts(self._client, artists, on_progress=emit)
            raw, _ = self._blacklist.filter_tracks(raw)
            ex_t = [t for pid in excl for t in self._client.get_playlist_tracks(pid, max_items=1000)]
            return ProposalBundle(curation=curate_tracks(raw, excluded_tracks=ex_t, dismissed_ids=dism, config=cfg), reserve_tracks=[])

        self._run_async(_run, lambda b: self._show_results(b, "Deep Cuts"))

    def _on_radar_clicked(self) -> None:
        if not self._client:
            return
        artists = parse_csv_tokens(self._seed_input.text())
        if not artists:
            QMessageBox.information(self, "Escribe un artista", "Escribe al menos un artista arriba para buscar estrenos recientes.")
            return
        cfg = FilterConfig(target_count=self._count_spin.value(), explicit_mode=self._explicit_mode)
        dism = tuple(self._dismissed_ids)

        def _run(emit):
            assert self._client is not None
            raw = find_new_releases(self._client, artists, days=90, on_progress=emit)
            raw, _ = self._blacklist.filter_tracks(raw)
            return ProposalBundle(curation=curate_tracks(raw, dismissed_ids=dism, config=cfg), reserve_tracks=[])

        self._run_async(_run, lambda b: self._show_results(b, "Estrenos 90d"))

    def _on_combine_clicked(self) -> None:
        if not self._client:
            return
        src = [
            str(self._combine_list.item(i).data(Qt.ItemDataRole.UserRole))
            for i in range(self._combine_list.count())
            if self._combine_list.item(i).checkState() == Qt.CheckState.Checked
        ]
        if not src:
            QMessageBox.information(self, "Marca tus playlists", "Selecciona al menos una playlist de la lista.")
            return
        cfg = FilterConfig(target_count=self._count_spin.value(), explicit_mode=self._explicit_mode)
        excl = tuple(self._excluded_ids)
        dism = tuple(self._dismissed_ids)
        op = str(self._set_op_combo.currentData() or "union")
        shuf = self._combine_shuffle_chk.isChecked()
        inter = self._combine_interleave_chk.isChecked()

        self._combine_btn.setEnabled(False)
        self._run_async(
            lambda emit: combine_playlists(
                self._client, src, excluded_playlist_ids=excl, dismissed_ids=dism, filter_config=cfg, operation=op, shuffle=shuf, interleave=inter, on_progress=emit  # type: ignore[arg-type]
            ),
            lambda b: (self._combine_btn.setEnabled(True), self._show_results(b, "Combinada")),
            lambda m: (self._combine_btn.setEnabled(True), self._on_error(m)),
        )

    def _on_resolve_pasted_text(self) -> None:
        if not self._client:
            return
        raw = self._paste_editor.toPlainText().strip()
        if not raw:
            return

        def _done(res) -> None:
            matched, unmatched = res
            self._preview_tracks = matched
            self._reserve_tracks = []
            self._render_table()
            self._results_sub.setText(f"{len(matched)} encontradas · {len(unmatched)} sin coincidencia")
            self._nav_results.setChecked(True)
            self._pages.setCurrentIndex(3)

        self._run_async(lambda emit: resolve_freeform_tracks(self._client, raw, on_progress=emit), _done)  # type: ignore[arg-type]

    def _show_results(self, bundle: ProposalBundle, label: str) -> None:
        self._preview_tracks = list(bundle.curation.tracks)
        self._reserve_tracks = list(bundle.reserve_tracks)
        c = bundle.curation
        self._results_sub.setText(
            f"{len(self._preview_tracks)} canciones · {c.removed_duplicates} repetidas quitadas · {c.removed_excluded} excluidas"
        )
        self._render_table()
        self._nav_results.setChecked(True)
        self._pages.setCurrentIndex(3)
        self._set_status(f"{label}: {len(self._preview_tracks)} canciones listas.")

    def _render_table(self) -> None:
        n = len(self._preview_tracks)
        self._nav_results.setText(f"🎵  Mi Lista ({n})")
        self._table.setRowCount(n)
        for row, track in enumerate(self._preview_tracks):
            self._table.setItem(row, 0, QTableWidgetItem(track.name))
            self._table.setItem(row, 1, QTableWidgetItem(track.artists_display))
            self._table.setItem(row, 2, QTableWidgetItem(track.album))
            self._table.setItem(row, 3, QTableWidgetItem(track.duration_display))

            box = QWidget()
            r_lay = QHBoxLayout(box)
            r_lay.setContentsMargins(4, 3, 4, 3)
            r_lay.setSpacing(6)
            b_play = QPushButton("▶")
            b_play.setObjectName("IconBtn")
            b_play.clicked.connect(lambda _=False, u=track.uri, nm=track.name: self._play_preview_track(u, nm))
            b_rep = QPushButton("↻")
            b_rep.setObjectName("IconBtn")
            b_rep.setEnabled(bool(self._reserve_tracks))
            b_rep.clicked.connect(lambda _=False, r=row: self._replace_track(r))
            b_del = QPushButton("✕")
            b_del.setObjectName("DangerIcon")
            b_del.clicked.connect(lambda _=False, r=row: self._remove_track(r))
            r_lay.addWidget(b_play)
            r_lay.addWidget(b_rep)
            r_lay.addWidget(b_del)
            self._table.setCellWidget(row, 4, box)
        self._sync_export_button()

    def _remove_track(self, row: int) -> None:
        if 0 <= row < len(self._preview_tracks):
            t = self._preview_tracks.pop(row)
            self._dismissed_ids.add(t.id)
            self._render_table()

    def _replace_track(self, row: int) -> None:
        if 0 <= row < len(self._preview_tracks) and self._reserve_tracks:
            old = self._preview_tracks[row]
            self._dismissed_ids.add(old.id)
            self._preview_tracks[row] = self._reserve_tracks.pop(0)
            self._render_table()

    def _play_preview_track(self, uri: str, name: str) -> None:
        if self._client:
            self._run_async(
                lambda _: self._client.play_track(uri, device_id=self._selected_device_id or None),  # type: ignore[union-attr]
                lambda _: self._set_status(f"Reproduciendo: {name}"),
            )

    def _queue_preview_track(self, uri: str, name: str) -> None:
        if self._client:
            self._run_async(
                lambda _: self._client.queue_track(uri, device_id=self._selected_device_id or None),  # type: ignore[union-attr]
                lambda _: self._set_status(f"En cola: {name}"),
            )

    def _blacklist_track(self, row: int) -> None:
        if 0 <= row < len(self._preview_tracks):
            t = self._preview_tracks.pop(row)
            self._blacklist.add_track(t.id)
            self._dismissed_ids.add(t.id)
            self._render_table()
            self._set_status(f"En Lista Negra: {t.name}")

    def _on_interleave_preview(self) -> None:
        if self._preview_tracks:
            self._preview_tracks = smart_interleave(self._preview_tracks)
            self._render_table()
            self._set_status("Artistas espaciados.")

    def _on_precache_lyrics(self) -> None:
        if not self._preview_tracks:
            return
        snap = list(self._preview_tracks)
        self._run_async(
            lambda emit: precache_lyrics_for_tracks(snap, on_progress=emit, is_cancelled=lambda: self._cancel_requested),
            lambda r: self._set_status(f"Letras listas: {r[0]} cacheadas, {r[1]} no encontradas."),
        )

    def _on_export_file(self) -> None:
        if not self._preview_tracks:
            return
        p, _ = QFileDialog.getSaveFileName(self, "Exportar", "ode_playlist.json", "JSON (*.json);;CSV (*.csv);;M3U8 (*.m3u8)")
        if p:
            export_tracks_to_file(self._preview_tracks, Path(p))
            self._set_status(f"Guardado en {Path(p).name}")

    def _on_import_file(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "Importar", "", "Playlists (*.json *.csv *.m3u *.m3u8)")
        if p:
            self._preview_tracks = import_tracks_from_file(Path(p))
            self._reserve_tracks = []
            self._render_table()
            self._nav_results.setChecked(True)
            self._pages.setCurrentIndex(3)

    def _on_export_mode_changed(self) -> None:
        needs_target = self._export_mode_combo.currentData() in ("append", "sync")
        self._playlist_name_input.setVisible(not needs_target)
        self._target_playlist_combo.setVisible(needs_target)

    def _sync_export_button(self) -> None:
        self._export_btn.setEnabled(bool(self._user and self._client and self._preview_tracks))

    def _on_export_clicked(self) -> None:
        if not self._client or not self._user or not self._preview_tracks:
            return
        mode = str(self._export_mode_combo.currentData() or "create")
        name = self._playlist_name_input.text().strip()
        if mode == "create" and not name:
            QMessageBox.information(self, "Ponle nombre", "Escribe un nombre para tu nueva playlist.")
            return
        tid = str(self._target_playlist_combo.currentData() or "")
        tname = self._target_playlist_combo.currentText()
        snap = list(self._preview_tracks)
        uid = self._user.id
        dry = self._dry_run_chk.isChecked()
        cover = self._upload_cover_chk.isChecked()

        self._export_btn.setEnabled(False)

        def _run(emit) -> ExportReport:
            assert self._client is not None
            rep = self._client.export_tracks(
                snap, user_id=uid, mode=mode, playlist_name=name, target_playlist_id=tid, target_playlist_name=tname, dry_run=dry, on_progress=emit
            )
            if cover and not dry and rep.playlist_id:
                emit("Subiendo portada...")
                theme = get_ui_theme(str(self._settings.get("uiTheme", "Spotify Obsidian")))
                jpeg = self._custom_cover_jpeg or generate_playlist_cover_jpeg(
                    rep.playlist_name,
                    template=self._cover_template,
                    photo_path=self._cover_photo_path or None,
                    accent_hex=theme.accent,
                )
                self._client.upload_playlist_cover(rep.playlist_id, jpeg)
            return rep

        def _done(rep: ExportReport) -> None:
            self._sync_export_button()
            QMessageBox.information(
                self,
                "¡Listo!",
                f"{rep.playlist_name}\n+{rep.added_count} añadidas · {rep.skipped_count} omitidas · {rep.failed_count} fallidas",
            )
            if rep.mode == "create" and not dry and rep.added_count > 0:
                self._load_user_context()

        self._run_async(_run, _done, lambda m: (self._sync_export_button(), self._on_error(m)))

    def _on_save_preset(self) -> None:
        name, ok = QInputDialog.getText(self, "Guardar Preset", "Nombre del preset:")
        if not ok or not name.strip():
            return
        self._presets.upsert(
            SmartPreset(
                name=name.strip(),
                queries=list(parse_csv_tokens(self._seed_input.text())),
                excluded_playlist_ids=list(self._excluded_ids),
                target_count=self._count_spin.value(),
                explicit_mode=self._explicit_mode.value,
            )
        )
        self._set_status(f"Preset '{name.strip()}' guardado.")

    def _on_open_blacklist_manager(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Lista Negra")
        dlg.resize(420, 380)
        dlg.setStyleSheet(_STYLESHEET)
        lay = QVBoxLayout(dlg)
        lst = QListWidget()

        def _fill() -> None:
            lst.clear()
            for a in sorted(self._blacklist.artists):
                it = QListWidgetItem(f"[Artista] {a}")
                it.setData(Qt.ItemDataRole.UserRole, ("artist", a))
                lst.addItem(it)
            for tid in sorted(self._blacklist.track_ids):
                it = QListWidgetItem(f"[Track] {tid}")
                it.setData(Qt.ItemDataRole.UserRole, ("track", tid))
                lst.addItem(it)

        _fill()
        lay.addWidget(lst, stretch=1)
        row = QHBoxLayout()
        b_del = QPushButton("Quitar")
        b_del.setObjectName("DangerIcon")

        def _rm() -> None:
            it = lst.currentItem()
            if not it:
                return
            k, v = it.data(Qt.ItemDataRole.UserRole)
            if k == "artist":
                self._blacklist.artists.discard(v)
                self._blacklist.save()
            else:
                self._blacklist.remove_track(v)
            _fill()

        b_del.clicked.connect(_rm)
        b_close = QPushButton("Cerrar")
        b_close.setObjectName("SoftBtn")
        b_close.clicked.connect(dlg.accept)
        row.addWidget(b_del)
        row.addStretch()
        row.addWidget(b_close)
        lay.addLayout(row)
        dlg.exec()

    def _on_open_cover_studio(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("🎨 Estudio de Portadas — Ode")
        dlg.resize(620, 440)
        dlg.setStyleSheet(self.styleSheet())
        lay = QHBoxLayout(dlg)
        lay.setSpacing(16)

        # Left: live preview
        preview_lbl = QLabel()
        preview_lbl.setFixedSize(300, 300)
        preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(preview_lbl)

        # Right: controls
        ctrl = QVBoxLayout()
        ctrl.setSpacing(10)

        tpl_combo = QComboBox()
        for t in COVER_TEMPLATES:
            tpl_combo.addItem(t, t)
        idx = tpl_combo.findData(self._cover_template)
        if idx >= 0:
            tpl_combo.setCurrentIndex(idx)

        title_edit = QLineEdit(self._playlist_name_input.text().strip() or "Ode Mix")
        sub_edit = QLineEdit("CURATED WITH ODE")

        photo_state = {"path": self._cover_photo_path}
        photo_lbl = QLabel(Path(self._cover_photo_path).name if self._cover_photo_path else "Sin foto (usa gradiente)")
        photo_lbl.setObjectName("PageSub")

        btn_photo = QPushButton("🖼 Subir tu foto...")
        btn_photo.setObjectName("SoftBtn")
        btn_clear_photo = QPushButton("Quitar foto")
        btn_clear_photo.setObjectName("DangerIcon")

        rendered = {"jpeg": b""}
        theme = get_ui_theme(str(self._settings.get("uiTheme", "Spotify Obsidian")))

        def _refresh_preview() -> None:
            jpeg = generate_playlist_cover_jpeg(
                title_edit.text().strip() or "Ode Mix",
                sub_edit.text().strip() or "CURATED WITH ODE",
                template=str(tpl_combo.currentData()),
                photo_path=photo_state["path"] or None,
                accent_hex=theme.accent,
                size=640,
            )
            rendered["jpeg"] = jpeg
            pix = QPixmap()
            pix.loadFromData(jpeg, "JPEG")
            preview_lbl.setPixmap(pix.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

        def _pick_photo() -> None:
            p, _ = QFileDialog.getOpenFileName(dlg, "Elige tu foto", "", "Imágenes (*.png *.jpg *.jpeg *.webp)")
            if p:
                photo_state["path"] = p
                photo_lbl.setText(Path(p).name)
                _refresh_preview()

        def _clear_photo() -> None:
            photo_state["path"] = ""
            photo_lbl.setText("Sin foto (usa gradiente)")
            _refresh_preview()

        btn_photo.clicked.connect(_pick_photo)
        btn_clear_photo.clicked.connect(_clear_photo)
        tpl_combo.currentIndexChanged.connect(_refresh_preview)
        title_edit.textChanged.connect(_refresh_preview)
        sub_edit.textChanged.connect(_refresh_preview)

        ctrl.addWidget(QLabel("Plantilla:"))
        ctrl.addWidget(tpl_combo)
        ctrl.addWidget(QLabel("Título en portada:"))
        ctrl.addWidget(title_edit)
        ctrl.addWidget(QLabel("Subtítulo:"))
        ctrl.addWidget(sub_edit)

        p_row = QHBoxLayout()
        p_row.addWidget(btn_photo)
        p_row.addWidget(btn_clear_photo)
        ctrl.addLayout(p_row)
        ctrl.addWidget(photo_lbl)
        ctrl.addStretch()

        btn_use = QPushButton("Usar esta portada")
        btn_use.setObjectName("BigGreen")

        def _accept() -> None:
            self._cover_template = str(tpl_combo.currentData())
            self._cover_photo_path = photo_state["path"]
            self._custom_cover_jpeg = rendered["jpeg"]
            self._upload_cover_chk.setChecked(True)
            self._set_status(f"Portada lista ({self._cover_template}).")
            dlg.accept()

        btn_use.clicked.connect(_accept)
        ctrl.addWidget(btn_use)
        lay.addLayout(ctrl, stretch=1)

        _refresh_preview()
        dlg.exec()

    # ── Page 4: Biblioteca & Preguntas ───────────────────────────────────────

    def _build_library_qa_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        top = QHBoxLayout()
        title_box = QVBoxLayout()
        t = QLabel("Explorar y preguntar sobre tus playlists")
        t.setObjectName("PageTitle")
        self._lib_status_lbl = QLabel("")
        self._lib_status_lbl.setObjectName("PageSub")
        title_box.addWidget(t)
        title_box.addWidget(self._lib_status_lbl)
        top.addLayout(title_box, stretch=1)

        self._lib_sync_btn = QPushButton("🔄  Leer mis playlists")
        self._lib_sync_btn.setObjectName("BigGreen")
        self._lib_sync_btn.clicked.connect(self._on_index_library_clicked)
        top.addWidget(self._lib_sync_btn)
        lay.addLayout(top)

        # Prompt input row
        ask_row = QHBoxLayout()
        self._lib_query_input = QLineEdit()
        self._lib_query_input.setPlaceholderText(
            'Ej: "Dame todas las canciones que tenga de Billie Eilish", "¿Qué artistas tengo?"'
        )
        self._lib_query_input.returnPressed.connect(self._on_ask_library)
        btn_ask = QPushButton("Preguntar")
        btn_ask.setObjectName("BigGreen")
        btn_ask.clicked.connect(self._on_ask_library)
        ask_row.addWidget(self._lib_query_input, stretch=1)
        ask_row.addWidget(btn_ask)
        lay.addLayout(ask_row)

        # Quick suggestion chips
        chips_row = QHBoxLayout()
        chips_row.setSpacing(8)
        self._lib_chip_artist = QPushButton('Canciones de Billie Eilish')
        self._lib_chip_artist.setObjectName("SecondaryBtn")
        self._lib_chip_artist.clicked.connect(
            lambda: self._run_library_query(
                f"Dame todas las canciones que tenga de {self._library_index.top_artist or 'Billie Eilish'}"
            )
        )
        btn_artists = QPushButton("¿Qué artistas tengo?")
        btn_artists.setObjectName("SecondaryBtn")
        btn_artists.clicked.connect(lambda: self._run_library_query("¿Qué artistas tengo?"))
        btn_playlists = QPushButton("¿Qué playlists tengo?")
        btn_playlists.setObjectName("SecondaryBtn")
        btn_playlists.clicked.connect(lambda: self._run_library_query("¿Qué playlists tengo?"))
        chips_row.addWidget(self._lib_chip_artist)
        chips_row.addWidget(btn_artists)
        chips_row.addWidget(btn_playlists)
        chips_row.addStretch()
        lay.addLayout(chips_row)

        # Summary + actions row
        res_row = QHBoxLayout()
        self._lib_summary_lbl = QLabel(
            'Pulsa "Leer mis playlists" y luego pregunta por cualquier artista, canción o playlist.'
        )
        self._lib_summary_lbl.setStyleSheet("font-size: 13px; font-weight: 600;")
        self._lib_send_btn = QPushButton("🎵  Enviar a Mi Lista")
        self._lib_send_btn.setObjectName("SecondaryBtn")
        self._lib_send_btn.setEnabled(False)
        self._lib_send_btn.clicked.connect(self._on_send_library_matches_to_list)
        self._lib_copy_btn = QPushButton("📋  Copiar")
        self._lib_copy_btn.setObjectName("SecondaryBtn")
        self._lib_copy_btn.setEnabled(False)
        self._lib_copy_btn.clicked.connect(self._on_copy_library_result)
        res_row.addWidget(self._lib_summary_lbl, stretch=1)
        res_row.addWidget(self._lib_send_btn)
        res_row.addWidget(self._lib_copy_btn)
        lay.addLayout(res_row)

        # Results table
        self._lib_table = QTableWidget(0, 5)
        self._lib_table.setHorizontalHeaderLabels(["Canción", "Artista", "Álbum", "Playlists", "Duración"])
        self._lib_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._lib_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._lib_table.verticalHeader().setVisible(False)
        self._lib_table.setAlternatingRowColors(True)
        hdr = self._lib_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        lay.addWidget(self._lib_table, stretch=1)

        self._refresh_library_status()
        return page

    def _refresh_library_status(self) -> None:
        idx = self._library_index
        if idx.playlists:
            self._lib_status_lbl.setText(
                f"{len(idx.playlists)} playlists · {idx.total_tracks} canciones · {idx.unique_artist_count} artistas"
            )
            top = idx.top_artist or "Billie Eilish"
            self._lib_chip_artist.setText(f"Canciones de {top}")
        else:
            self._lib_status_lbl.setText("Sin indexar todavía. Conecta Spotify y pulsa 'Leer mis playlists'.")
            self._lib_chip_artist.setText("Canciones de Billie Eilish")

    def _on_index_library_clicked(self) -> None:
        if not self._client:
            QMessageBox.information(self, "Spotify", "Primero conecta tu cuenta de Spotify.")
            return

        def _work(emit) -> LibraryIndex:
            def _progress(i: int, total: int, name: str) -> None:
                emit(f"Leyendo playlist {i}/{total}: {name}")

            idx = LibraryIndex.fetch_from_client(self._client, progress_cb=_progress)
            idx.save()
            return idx

        def _done(idx: LibraryIndex) -> None:
            self._library_index = idx
            self._refresh_library_status()
            self._refresh_dashboard_widgets()
            self._set_status(
                f"Biblioteca lista: {len(idx.playlists)} playlists · {idx.total_tracks} canciones."
            )

        self._run_async(_work, _done)

    def _on_ask_library(self) -> None:
        self._run_library_query(self._lib_query_input.text())

    def _run_library_query(self, text: str) -> None:
        self._lib_query_input.setText(text)
        result = query_library(text, self._library_index)
        self._last_library_result = result
        self._lib_summary_lbl.setText(result.summary)
        self._lib_send_btn.setEnabled(bool(result.matches))
        self._lib_copy_btn.setEnabled(bool(result.matches or result.artists or result.playlists))

        if result.matches:
            self._lib_table.setColumnCount(5)
            self._lib_table.setHorizontalHeaderLabels(["Canción", "Artista", "Álbum", "Playlists", "Duración"])
            self._lib_table.setRowCount(len(result.matches))
            for row, m in enumerate(result.matches):
                self._lib_table.setItem(row, 0, QTableWidgetItem(m.track.name))
                self._lib_table.setItem(row, 1, QTableWidgetItem(m.track.artists_display))
                self._lib_table.setItem(row, 2, QTableWidgetItem(m.track.album))
                self._lib_table.setItem(row, 3, QTableWidgetItem(", ".join(m.playlists)))
                self._lib_table.setItem(row, 4, QTableWidgetItem(m.track.duration_display))
        elif result.artists:
            self._lib_table.setColumnCount(3)
            self._lib_table.setHorizontalHeaderLabels(["Artista", "Canciones", "Playlists"])
            self._lib_table.setRowCount(len(result.artists))
            for row, a in enumerate(result.artists):
                self._lib_table.setItem(row, 0, QTableWidgetItem(a.artist))
                self._lib_table.setItem(row, 1, QTableWidgetItem(str(a.track_count)))
                self._lib_table.setItem(row, 2, QTableWidgetItem(", ".join(a.playlists)))
        elif result.playlists:
            self._lib_table.setColumnCount(2)
            self._lib_table.setHorizontalHeaderLabels(["Playlist", "Canciones"])
            self._lib_table.setRowCount(len(result.playlists))
            for row, (name, count) in enumerate(result.playlists):
                self._lib_table.setItem(row, 0, QTableWidgetItem(name))
                self._lib_table.setItem(row, 1, QTableWidgetItem(str(count)))
        else:
            self._lib_table.setRowCount(0)

    def _on_send_library_matches_to_list(self) -> None:
        if not self._last_library_result or not self._last_library_result.matches:
            return
        tracks = [m.track for m in self._last_library_result.matches]
        self._preview_tracks = tracks
        self._reserve_tracks = []
        self._render_table()
        self._results_sub.setText(f"{len(tracks)} canciones desde tu biblioteca")
        self._nav_results.setChecked(True)
        self._pages.setCurrentIndex(3)
        self._set_status(f"{len(tracks)} canciones enviadas a Mi Lista.")

    def _on_copy_library_result(self) -> None:
        if not self._last_library_result:
            return
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(self._last_library_result.copyable_text())
            self._set_status("Resultado copiado al portapapeles.")

    def apply_theme(self, theme_name: str) -> None:
        self._current_theme_name = theme_name
        theme = get_ui_theme(theme_name)
        self.setStyleSheet(build_studio_stylesheet(theme))
        if hasattr(self, "_sparkline"):
            self._sparkline.set_theme_accent(theme.accent)
        if hasattr(self, "_top_theme_btn"):
            self._top_theme_btn.setText(f"🎨 {theme.name}")

    def _set_status(self, msg: str) -> None:
        self._status_label.setText(msg)

    def _on_error(self, msg: str) -> None:
        self._set_status(f"Error: {msg}")
        QMessageBox.critical(self, "Error", msg)
