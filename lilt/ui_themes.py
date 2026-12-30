"""35 curated UI themes (20 Oscuros, 5 Claros, 10 Pastel suave) and Qt stylesheets for Ode."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class UiTheme:
    name: str
    category: str  # "Oscuros" | "Claros" | "Pastel suave"
    is_light: bool
    bg: str
    sidebar: str
    card: str
    input_bg: str
    border: str
    text: str
    muted: str
    accent: str
    secondary: str
    accent_hover: str
    accent_fg: str
    accent_soft_bg: str
    danger_bg: str
    danger_fg: str


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    s = h.lstrip("#")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def _blend(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return _rgb_to_hex(
        round(r1 + (r2 - r1) * t),
        round(g1 + (g2 - g1) * t),
        round(b1 + (b2 - b1) * t),
    )


def _luminance(h: str) -> float:
    r, g, b = _hex_to_rgb(h)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def _make(name: str, category: str, bg: str, surface: str, text: str, primary: str, secondary: str) -> UiTheme:
    is_light = _luminance(bg) > 0.55
    accent_fg = "#111318" if _luminance(primary) > 0.60 else "#FFFFFF"
    accent_hover = _blend(primary, "#000000" if is_light else "#FFFFFF", 0.14)
    border = _blend(surface, text, 0.14 if is_light else 0.16)
    muted = _blend(text, bg, 0.36)
    input_bg = _blend(bg, surface, 0.55) if not is_light else _blend(surface, "#FFFFFF", 0.45)
    accent_soft_bg = _blend(bg, primary, 0.18 if is_light else 0.22)
    danger_bg = "#FCE7E9" if is_light else "#361B22"
    danger_fg = "#C62828" if is_light else "#FF6B81"
    return UiTheme(
        name=name,
        category=category,
        is_light=is_light,
        bg=bg,
        sidebar=surface,
        card=surface,
        input_bg=input_bg,
        border=border,
        text=text,
        muted=muted,
        accent=primary,
        secondary=secondary,
        accent_hover=accent_hover,
        accent_fg=accent_fg,
        accent_soft_bg=accent_soft_bg,
        danger_bg=danger_bg,
        danger_fg=danger_fg,
    )


_THEME_LIST: tuple[UiTheme, ...] = (
    # Oscuros (20)
    _make("Carbón Neón", "Oscuros", "#121212", "#1E1E1E", "#EAEAEA", "#00E5FF", "#FF4081"),
    _make("Medianoche", "Oscuros", "#0B1020", "#151C32", "#E1E7F5", "#6C8CFF", "#B48CFF"),
    _make("Bosque Nocturno", "Oscuros", "#0F1A14", "#18271E", "#DCE8DF", "#5FD38D", "#D9B86C"),
    _make("Obsidiana", "Oscuros", "#0D0D0F", "#19191D", "#F2F2F2", "#8B5CF6", "#22D3EE"),
    _make("Brasa", "Oscuros", "#1A1110", "#271A18", "#F1E3DD", "#FF6B35", "#FFC15E"),
    _make("Abismo", "Oscuros", "#06141B", "#0E232E", "#D5ECF2", "#1FB6C9", "#7EE8B5"),
    _make("Vino Tinto", "Oscuros", "#1B0E14", "#2A1620", "#F3E1E8", "#E0527A", "#F2A65A"),
    _make("Synthwave", "Oscuros", "#1A1033", "#261847", "#F4E9FF", "#FF2E97", "#2DE2E6"),
    _make("Grafito", "Oscuros", "#1C1F24", "#272B32", "#D7DAE0", "#61AFEF", "#98C379"),
    _make("Café Espresso", "Oscuros", "#17120F", "#231C17", "#EBDFD3", "#C8905A", "#8FB996"),
    _make("Aurora", "Oscuros", "#0C1418", "#152228", "#E0F2EF", "#4FFFB0", "#9D7BFF"),
    _make("Terminal", "Oscuros", "#050805", "#0E150E", "#C8F7C5", "#39FF14", "#A3E635"),
    _make("Nebulosa", "Oscuros", "#130F26", "#1F1A3A", "#E8E4FA", "#A78BFA", "#F472B6"),
    _make("Acero Azul", "Oscuros", "#10171F", "#1A2430", "#D6E0EA", "#4C9BE8", "#94B4D1"),
    _make("Oro Negro", "Oscuros", "#0E0E0C", "#1A1915", "#EFEAD8", "#D4AF37", "#B8975A"),
    _make("Cereza Eléctrica", "Oscuros", "#140A0C", "#211114", "#FAE8EA", "#FF3B5C", "#FF8FA3"),
    _make("Musgo", "Oscuros", "#171A12", "#22261A", "#E3E6D3", "#A3B65C", "#D9925B"),
    _make("Tinta China", "Oscuros", "#111118", "#1C1C27", "#DCDCE5", "#E85D4A", "#7A9CC6"),
    _make("Glaciar Nocturno", "Oscuros", "#161C26", "#212A37", "#E5EDF5", "#88C9E8", "#A8D8C8"),
    _make("Ultravioleta", "Oscuros", "#0F0720", "#1B0F35", "#EDE5FF", "#9B30FF", "#00F5D4"),
    # Claros (5)
    _make("Nieve", "Claros", "#FFFFFF", "#F4F6F8", "#1A1D21", "#2563EB", "#7C3AED"),
    _make("Papel", "Claros", "#FCFAF5", "#F2EEE4", "#2B2A27", "#B45309", "#0F766E"),
    _make("Menta Fresca", "Claros", "#F7FDFB", "#E8F7F1", "#10261F", "#059669", "#0284C7"),
    _make("Cítrico", "Claros", "#FFFDF5", "#FFF4D1", "#27200D", "#EA580C", "#CA8A04"),
    _make("Cielo Abierto", "Claros", "#F8FBFF", "#EAF2FD", "#0F1E33", "#0369A1", "#DB2777"),
    # Pastel suave (10)
    _make("Lavanda", "Pastel suave", "#EEEAF6", "#E3DDF0", "#3B3552", "#8E7CC3", "#C38EB4"),
    _make("Durazno", "Pastel suave", "#F8EAE1", "#F1DCCF", "#4A362E", "#D98E73", "#C9A66B"),
    _make("Salvia", "Pastel suave", "#E8EEE6", "#DAE4D7", "#2F3D32", "#7A9E7E", "#B5A27A"),
    _make("Algodón de Azúcar", "Pastel suave", "#F6E8EF", "#EFD9E5", "#46303D", "#CF7FA5", "#7FA9CF"),
    _make("Brisa", "Pastel suave", "#E5EFF4", "#D5E5ED", "#2B3C47", "#6A9FB8", "#8FBFAE"),
    _make("Vainilla", "Pastel suave", "#F5F0DF", "#ECE4CB", "#423C28", "#BFA14A", "#9AAE7A"),
    _make("Pistache", "Pastel suave", "#EBF1DD", "#DFE8CA", "#353D25", "#8FAA55", "#D4927A"),
    _make("Coral Suave", "Pastel suave", "#F7E6E3", "#F0D5D1", "#4A2F2D", "#D9746C", "#6FA8A0"),
    _make("Lila Niebla", "Pastel suave", "#ECE8EE", "#E0DAE4", "#3A3540", "#9A82A8", "#7F93B5"),
    _make("Arena Rosada", "Pastel suave", "#F1E7E2", "#E7D9D2", "#43352F", "#B98478", "#8C9A86"),
)

UI_THEMES: dict[str, UiTheme] = {t.name: t for t in _THEME_LIST}
DEFAULT_PC_THEME = "Nebulosa"


def get_ui_theme(name: str) -> UiTheme:
    return UI_THEMES.get(name, UI_THEMES[DEFAULT_PC_THEME])


def build_studio_stylesheet(theme: UiTheme) -> str:
    return f"""
QWidget#PlaylistStudio {{
    background-color: {theme.bg};
    color: {theme.text};
    font-size: 13px;
}}
QLabel, QCheckBox {{
    background-color: transparent;
    color: {theme.text};
}}
QFrame#Sidebar {{
    background-color: {theme.sidebar};
    border: 1px solid {theme.border};
    border-radius: 18px;
}}
QFrame#TopBarCard {{
    background-color: transparent;
    border: none;
}}
QFrame#HeroCard {{
    background-color: {theme.card};
    border: 1px solid {theme.border};
    border-radius: 18px;
}}
QFrame#StatRowCard {{
    background-color: {theme.input_bg};
    border: 1px solid {theme.border};
    border-radius: 12px;
}}
QFrame#CollectionCard {{
    background-color: {theme.card};
    border: 1px solid {theme.border};
    border-radius: 16px;
}}
QFrame#CollectionCard:hover {{
    border-color: {theme.accent};
}}
QLabel#BrandTitle {{
    font-size: 18px;
    font-weight: 800;
    color: {theme.text};
    letter-spacing: 0.5px;
}}
QLabel#PageTitle {{
    font-size: 22px;
    font-weight: 800;
    color: {theme.text};
}}
QLabel#SectionTitle {{
    font-size: 15px;
    font-weight: 700;
    color: {theme.text};
}}
QLabel#PageSub {{
    font-size: 12px;
    color: {theme.muted};
}}
QLabel#StatPill {{
    background-color: {theme.card};
    border: 1px solid {theme.border};
    border-radius: 12px;
    padding: 7px 14px;
    color: {theme.text};
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#NavBtn {{
    background-color: transparent;
    border: none;
    border-radius: 12px;
    padding: 11px 14px;
    text-align: left;
    color: {theme.muted};
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#NavBtn:hover {{
    background-color: {theme.input_bg};
    color: {theme.text};
}}
QPushButton#NavBtn:checked {{
    background-color: {theme.accent_soft_bg};
    color: {theme.accent};
    border-left: 3px solid {theme.accent};
    font-weight: 700;
}}
QPushButton#BigGreen {{
    background-color: {theme.accent};
    border: none;
    border-radius: 14px;
    padding: 10px 22px;
    color: {theme.accent_fg};
    font-size: 13px;
    font-weight: 800;
}}
QPushButton#BigGreen:hover {{
    background-color: {theme.accent_hover};
}}
QPushButton#BigGreen:disabled {{
    background-color: {theme.border};
    color: {theme.muted};
}}
QPushButton#SoftBtn {{
    background-color: {theme.input_bg};
    border: 1px solid {theme.border};
    border-radius: 12px;
    padding: 7px 14px;
    color: {theme.text};
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#SoftBtn:hover {{
    border-color: {theme.accent};
    background-color: {theme.accent_soft_bg};
}}
QPushButton#MiniAccentBtn {{
    background-color: {theme.accent};
    border: none;
    border-radius: 12px;
    padding: 5px 12px;
    color: {theme.accent_fg};
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#MiniAccentBtn:hover {{
    background-color: {theme.accent_hover};
}}
QPushButton#MiniSoftBtn {{
    background-color: {theme.input_bg};
    border: 1px solid {theme.border};
    border-radius: 12px;
    padding: 5px 12px;
    color: {theme.text};
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#MiniSoftBtn:hover {{
    border-color: {theme.accent};
}}
QPushButton#IconBtn {{
    background-color: {theme.card};
    border: 1px solid {theme.border};
    border-radius: 10px;
    padding: 6px 10px;
    color: {theme.text};
    font-weight: 700;
}}
QPushButton#IconBtn:hover {{
    border-color: {theme.accent};
}}
QPushButton#DangerIcon {{
    background-color: {theme.danger_bg};
    border: none;
    border-radius: 10px;
    padding: 6px 10px;
    color: {theme.danger_fg};
    font-weight: 700;
}}
QLineEdit, QSpinBox, QComboBox, QTextEdit, QListWidget {{
    background-color: {theme.input_bg};
    border: 1px solid {theme.border};
    border-radius: 12px;
    padding: 9px 14px;
    color: {theme.text};
    font-size: 13px;
}}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    width: 18px;
    border: none;
    background: transparent;
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border-color: {theme.accent};
}}
QListWidget::item {{
    padding: 8px 10px;
    border-radius: 10px;
}}
QListWidget::item:hover {{
    background-color: {theme.accent_soft_bg};
}}
QTableWidget {{
    background-color: {theme.sidebar};
    alternate-background-color: {theme.input_bg};
    border: 1px solid {theme.border};
    border-radius: 16px;
    gridline-color: transparent;
    selection-background-color: {theme.accent_soft_bg};
    color: {theme.text};
}}
QHeaderView::section {{
    background-color: {theme.sidebar};
    color: {theme.muted};
    border: none;
    border-bottom: 1px solid {theme.border};
    padding: 10px 8px;
    font-size: 12px;
    font-weight: 700;
}}
QProgressBar {{
    background-color: {theme.input_bg};
    border: none;
    border-radius: 3px;
    max-height: 5px;
}}
QProgressBar::chunk {{
    background-color: {theme.accent};
    border-radius: 3px;
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {theme.border};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""


def build_shell_stylesheet(theme: UiTheme) -> str:
    return f"""
QWidget {{ background-color: {theme.bg}; color: {theme.text}; }}
QLabel, QCheckBox {{ background-color: transparent; }}
QFrame#OdeTopBar {{
    background-color: {theme.sidebar};
    border: 1px solid {theme.border};
    border-radius: 14px;
}}
QPushButton#OdePillBtn {{
    background-color: {theme.card};
    border: 1px solid {theme.border};
    border-radius: 10px;
    padding: 6px 12px;
    color: {theme.text};
    font-weight: 600;
}}
QPushButton#OdePillBtn:hover {{ border-color: {theme.accent}; }}
QPushButton#OdeAccentBtn {{
    background-color: {theme.accent};
    border: none;
    border-radius: 10px;
    padding: 6px 14px;
    color: {theme.accent_fg};
    font-weight: 700;
}}
QPushButton#OdeAccentBtn:hover {{ background-color: {theme.accent_hover}; }}
QTabWidget::pane {{ border: none; background: transparent; }}
QTabBar::tab {{
    background: transparent;
    color: {theme.muted};
    padding: 9px 18px;
    font-weight: 600;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {theme.text};
    border-bottom: 2px solid {theme.accent};
}}
"""
