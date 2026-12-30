"""18 curated UI themes (including Midnight Purple & Minimal Light) and Qt stylesheets for Ode."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class UiTheme:
    name: str
    bg: str
    sidebar: str
    card: str
    input_bg: str
    border: str
    text: str
    muted: str
    accent: str
    accent_hover: str
    accent_fg: str
    accent_soft_bg: str
    danger_bg: str
    danger_fg: str


UI_THEMES: dict[str, UiTheme] = {
    "Midnight Purple": UiTheme(
        "Midnight Purple", "#0E1019", "#151726", "#181B2C", "#1E2236", "#262A42",
        "#F3F4FA", "#8B90B2", "#5B5CE6", "#7071F5", "#FFFFFF", "#25274D", "#351B28", "#FF6B81",
    ),
    "Minimal Light": UiTheme(
        "Minimal Light", "#F7F7F7", "#FFFFFF", "#FFFFFF", "#F2F2F2", "#E2E2E2",
        "#121212", "#6E6E6E", "#121212", "#2C2C2C", "#FFFFFF", "#EAEAEA", "#FDECEC", "#C62828",
    ),
    "Spotify Obsidian": UiTheme(
        "Spotify Obsidian", "#090B0E", "#0F1217", "#13171E", "#0C0F14", "#1F2530",
        "#F3F4F6", "#8E98A8", "#1ED760", "#2EE46F", "#06120A", "#162B1E", "#29181B", "#FCA5A5",
    ),
    "Catppuccin Mocha": UiTheme(
        "Catppuccin Mocha", "#11111B", "#181825", "#1E1E2E", "#181825", "#313244",
        "#CDD6F4", "#A6ADC8", "#CBA6F7", "#D9BEFA", "#11111B", "#2A2438", "#361E27", "#F38BA8",
    ),
    "Catppuccin Latte": UiTheme(
        "Catppuccin Latte", "#EFF1F5", "#E6E9EF", "#FFFFFF", "#F8FAFC", "#CCD0DA",
        "#4C4F69", "#6C6F85", "#8839EF", "#9B56F5", "#FFFFFF", "#EAE0FA", "#F8DCE0", "#D20F39",
    ),
    "Tokyo Night": UiTheme(
        "Tokyo Night", "#16161E", "#1A1B26", "#1F2335", "#16161E", "#292E42",
        "#C0CAF5", "#7AA2F7", "#7AA2F7", "#89B4FA", "#15161E", "#232B42", "#341E28", "#F7768E",
    ),
    "Dracula": UiTheme(
        "Dracula", "#1E1F29", "#242633", "#282A36", "#1E1F29", "#44475A",
        "#F8F8F2", "#A4B0D6", "#BD93F9", "#CAA9FA", "#1E1F29", "#342C4A", "#3B1F2B", "#FF5555",
    ),
    "Nord": UiTheme(
        "Nord", "#242933", "#2E3440", "#3B4252", "#2E3440", "#4C566A",
        "#ECEFF4", "#A3B1C6", "#88C0D0", "#8FBCBB", "#242933", "#354652", "#42282D", "#BF616A",
    ),
    "Gruvbox Dark": UiTheme(
        "Gruvbox Dark", "#1D2021", "#282828", "#32302F", "#282828", "#504945",
        "#EBDBB2", "#A89984", "#FABD2F", "#FBD05B", "#1D2021", "#3D3522", "#3C2222", "#FB4934",
    ),
    "One Dark Pro": UiTheme(
        "One Dark Pro", "#21252B", "#282C34", "#2C313C", "#21252B", "#3E4451",
        "#ABB2BF", "#7F848E", "#61AFEF", "#7BC0F8", "#181C22", "#243445", "#3A2326", "#E06C75",
    ),
    "Monokai Pro": UiTheme(
        "Monokai Pro", "#221F22", "#2D2A2E", "#363338", "#221F22", "#49464B",
        "#FCFCFA", "#939293", "#FFD866", "#FFE28A", "#221F22", "#3F3828", "#3F2429", "#FF6188",
    ),
    "Rosé Pine": UiTheme(
        "Rosé Pine", "#191724", "#1F1D2E", "#26233A", "#191724", "#403D52",
        "#E0DEF4", "#908CAA", "#EBBCBA", "#F2CECC", "#191724", "#382B36", "#3A202D", "#EB6F92",
    ),
    "Everforest Dark": UiTheme(
        "Everforest Dark", "#232A2E", "#2D353B", "#343F44", "#232A2E", "#475258",
        "#D3C6AA", "#9DA9A0", "#A7C080", "#B8CF95", "#232A2E", "#323F33", "#402A2C", "#E67E80",
    ),
    "Kanagawa": UiTheme(
        "Kanagawa", "#16161D", "#1F1F28", "#2A2A37", "#16161D", "#363646",
        "#DCD7BA", "#9CABCA", "#7E9CD8", "#95B0E5", "#16161D", "#252C3D", "#3B2228", "#E46876",
    ),
    "SynthWave '84": UiTheme(
        "SynthWave '84", "#1A1528", "#241B35", "#2B213A", "#1A1528", "#463465",
        "#F4EEF8", "#B5A5D6", "#FF7EDB", "#FF9CE5", "#1A1528", "#3E2347", "#421D32", "#FE4450",
    ),
    "GitHub Dark Dimmed": UiTheme(
        "GitHub Dark Dimmed", "#1C2128", "#22272E", "#2D333B", "#1C2128", "#373E47",
        "#ADBAC7", "#768390", "#539BF5", "#6CB6FF", "#1C2128", "#223247", "#3C2326", "#F47067",
    ),
    "Ayu Mirage": UiTheme(
        "Ayu Mirage", "#171B24", "#1F2430", "#242B38", "#171B24", "#333C4D",
        "#CBCCC6", "#707A8C", "#FFCC66", "#FFD985", "#171B24", "#383226", "#3C2428", "#F28779",
    ),
    "Solarized Light": UiTheme(
        "Solarized Light", "#FDF6E3", "#EEE8D5", "#F5EFDC", "#FFFFFF", "#D6CEB8",
        "#073642", "#586E75", "#268BD2", "#379CE3", "#FFFFFF", "#DCEBF5", "#F8DFDC", "#DC322F",
    ),
}


def get_ui_theme(name: str) -> UiTheme:
    return UI_THEMES.get(name, UI_THEMES["Midnight Purple"])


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
    background-color: {theme.card};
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
    background-color: {theme.card};
}}
QTableWidget {{
    background-color: {theme.sidebar};
    alternate-background-color: {theme.card};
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
    background-color: {theme.card};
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
