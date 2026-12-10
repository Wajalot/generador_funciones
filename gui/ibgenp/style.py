"""The look: KiBarra's layout with iBGenP's colours (the phone's Theme.kt, which
are iBDoe's) and the board's green and red for the output block."""

from __future__ import annotations

from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"

NIGHT = "#0B1220"
SURFACE = "#141D2E"
FIELD = "#0F1828"
LINE = "#26324A"
TEXT = "#F2F6FC"
MUTED = "#9AA8BE"
DIM = "#6B7A93"
CYAN = "#00A9FF"
CYAN_DARK = "#0E2A40"
MAGENTA = "#FF04E1"
MAGENTA_SOFT = "#FF7DEB"
MAGENTA_DARK = "#2A0D27"
GREEN = "#36D399"
GREEN_DARK = "#0F2A22"
AMBER = "#FFB547"
AMBER_DARK = "#2E2310"
RED = "#FF5C6C"
RED_DARK = "#2E1218"

# The board's screen (firmware/lib/StatusDisplay), Joseba's design: the output
# block is green while it runs and red when it is stopped.
OUTPUT_GREEN = "#008232"
OUTPUT_RED = "#AA1414"
OFFLINE_GREY = "#2A3346"

CONDENSED_FILE = ASSETS / "NotoSansDisplay-CondensedBold.ttf"   # OFL 1.1, assets/OFL.txt
condensed_family = "sans-serif"   # set by load_fonts()


def load_fonts() -> None:
    """Big numbers in Noto Sans Display Condensed Bold, carried inside the app as on the phone."""
    global condensed_family
    from PySide6.QtGui import QFontDatabase
    font_id = QFontDatabase.addApplicationFont(str(CONDENSED_FILE))
    families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
    # The file names two families: "Noto Sans Display" (shared with the system's
    # wide fonts, which would win) and "Noto Sans Display Condensed".
    condensed = [f for f in families if "Condensed" in f]
    if condensed or families:
        condensed_family = (condensed or families)[0]


def big(size_pt: float, colour: str = TEXT) -> str:
    """Stylesheet of a big number, read at a glance."""
    return (f"font-family: '{condensed_family}'; font-weight: 700; font-size: {size_pt}pt; "
            f"color: {colour}; background: transparent; border: none;")


SHEET = f"""
QWidget {{ background-color: {NIGHT}; color: {TEXT}; font-size: 10.5pt; }}
QLabel {{ background: transparent; }}
QToolTip {{ background-color: {SURFACE}; color: {TEXT}; border: 1px solid {LINE}; padding: 4px; }}

QGroupBox {{
    background-color: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px;
    margin-top: 14px; padding: 12px 10px 10px 10px;
    font-weight: 700; color: {MUTED};
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; background-color: {NIGHT}; }}
QGroupBox QWidget {{ background-color: {SURFACE}; }}
QGroupBox QLineEdit, QGroupBox QComboBox {{ background-color: {FIELD}; }}

QPushButton {{
    background-color: {SURFACE}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 8px;
    padding: 7px 16px; font-weight: 700;
}}
QPushButton:hover {{ border-color: {CYAN}; }}
QPushButton:pressed {{ background-color: {CYAN_DARK}; }}
QPushButton:checked {{ background-color: {CYAN_DARK}; border-color: {CYAN}; color: {CYAN}; }}
QPushButton:disabled {{ color: {DIM}; border-color: {LINE}; background-color: {SURFACE}; }}
QPushButton[kind="primary"] {{ background-color: {CYAN}; color: {NIGHT}; border: none; }}
QPushButton[kind="primary"]:hover {{ background-color: #33BAFF; }}
QPushButton[kind="primary"]:disabled {{ background-color: {CYAN_DARK}; color: {DIM}; }}
QPushButton[kind="go"] {{ background-color: {OUTPUT_GREEN}; color: white; border: none; font-size: 13pt; padding: 10px; }}
QPushButton[kind="go"]:hover {{ background-color: #00A03E; }}
QPushButton[kind="go"]:disabled {{ background-color: #11301F; color: {DIM}; }}
QPushButton[kind="stop"] {{ background-color: {OUTPUT_RED}; color: white; border: none; font-size: 13pt; padding: 10px; }}
QPushButton[kind="stop"]:hover {{ background-color: #C81E1E; }}
QPushButton[kind="stop"]:disabled {{ background-color: #2E1414; color: {DIM}; }}
QPushButton[kind="danger"] {{ background-color: {MAGENTA_DARK}; color: {MAGENTA_SOFT}; border: 1px solid {MAGENTA}; }}
QPushButton[kind="danger"]:hover {{ background-color: #3D1238; }}

QLineEdit, QComboBox {{
    background-color: {FIELD}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 6px;
    padding: 5px 8px; selection-background-color: {CYAN}; selection-color: {NIGHT};
}}
QLineEdit:focus, QComboBox:focus {{ border-color: {CYAN}; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {DIM}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background-color: {SURFACE}; color: {TEXT}; border: 1px solid {LINE};
    selection-background-color: {CYAN_DARK}; selection-color: {CYAN};
}}
QRadioButton {{ background: transparent; spacing: 8px; }}
QRadioButton::indicator {{ width: 12px; height: 12px; border-radius: 8px; border: 2px solid {MUTED}; background: {FIELD}; }}
QRadioButton::indicator:checked {{ border-color: {CYAN}; background: {CYAN}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: {NIGHT}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}


QProgressBar {{
    background-color: {FIELD}; border: 1px solid {LINE}; border-radius: 6px; text-align: center;
    color: {TEXT}; min-height: 22px;
}}
QProgressBar::chunk {{ background-color: {CYAN}; border-radius: 5px; }}
QPlainTextEdit {{ background-color: {FIELD}; border: 1px solid {LINE}; border-radius: 6px; color: {MUTED}; }}
QCheckBox {{ background: transparent; spacing: 8px; }}
QCheckBox::indicator {{ width: 13px; height: 13px; border-radius: 3px; border: 2px solid {MUTED}; background: {FIELD}; }}
QCheckBox::indicator:checked {{ border-color: {CYAN}; background: {CYAN}; }}
"""
