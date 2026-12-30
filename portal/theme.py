"""Design tokens, fonts, icons and the application stylesheet.

The chrome is neutral ink and paper. The only colours belong to the four universes, and
they mean "this universe" everywhere they appear. The one repeated shape is the slanted
gutter from the Versus artwork: SLANT is its horizontal run per unit of height.
"""
from dataclasses import dataclass
from functools import lru_cache

from PyQt5.QtCore import QByteArray, QObject, QRectF, QSettings, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QPainter, QPalette, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QApplication

from .config import FONTS, ICONS

SLANT = 0.18
RADIUS = 6
CONTROL = 36

# Type scale in pixels.
SMALL, BODY, LEAD, TITLE, DISPLAY, HERO = 13, 14, 16, 22, 34, 60


@dataclass(frozen=True)
class Tokens:
    name: str
    bg: str
    surface: str
    raised: str
    line: str
    field: str  # borders of things you can type in, at least 3:1 on the surface
    text: str
    text2: str
    text3: str
    primary: str
    on_primary: str
    track: str
    muted_bar: str
    danger: str
    success: str
    marvel: str
    dc: str
    anime: str
    manhwa: str

    def universe(self, key):
        return QColor(getattr(self, key)) if key else QColor(self.text2)


# The universe colours pass the lightness, chroma, colour-blindness and contrast checks as
# a set on each surface, so any two can face each other on the Versus page.
DARK = Tokens(
    "dark", bg="#0E0F11", surface="#17181B", raised="#212327", line="#2A2C31", field="#6B6E76",
    text="#F3F2EE", text2="#B7B7B2", text3="#8F8F8B", primary="#F3F2EE", on_primary="#0E0F11",
    track="#26282D", muted_bar="#565961", danger="#FF7A74", success="#4CCB9F",
    marvel="#E8303D", dc="#2F84F6", anime="#CC8A1A", manhwa="#1DB593")
LIGHT = Tokens(
    "light", bg="#E9EAEC", surface="#FFFFFF", raised="#F2F3F4", line="#DCDEE1", field="#878A91",
    text="#16171A", text2="#4B4D52", text3="#64666B", primary="#16171A", on_primary="#FFFFFF",
    track="#E6E8EA", muted_bar="#A9ACB2", danger="#B3261E", success="#0B7A55",
    marvel="#CD1D29", dc="#155AC1", anime="#C77905", manhwa="#148F76")

# Comic ink and paper stay the same in both themes: captions and the Versus stage use them.
INK, PAPER = QColor("#0B0B0D"), QColor("#F4F4F1")


class _Theme(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.t = DARK

    def load(self):
        saved = QSettings("ComicCharacterPortal", "Portal").value("theme", "dark")
        self._apply(LIGHT if saved == "light" else DARK)

    def toggle(self):
        self._apply(DARK if self.t is LIGHT else LIGHT)
        QSettings("ComicCharacterPortal", "Portal").setValue("theme", self.t.name)

    def _apply(self, tokens):
        self.t = tokens
        app = QApplication.instance()
        app.setPalette(_palette(tokens))
        app.setStyleSheet(_stylesheet(tokens))
        self.changed.emit()


theme = _Theme()


def font(size=BODY, face="Text"):
    """face is one of Text, Medium, Semibold or Display."""
    f = QFont(f"Portal {face}")
    f.setPixelSize(size)
    return f


def load_fonts():
    for path in sorted(FONTS.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))
    QApplication.setFont(font())


def mix(a, b, amount):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * amount) for x, y in
                    zip((a.red(), a.green(), a.blue()), (b.red(), b.green(), b.blue()))))


@lru_cache(maxsize=256)
def _icon(name, size, colour, dpr):
    svg = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    svg = svg.replace("currentColor", colour).replace('stroke-width="2"', 'stroke-width="1.75"')
    pix = QPixmap(round(size * dpr), round(size * dpr))
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    pix.setDevicePixelRatio(dpr)
    return pix


def draw_icon(painter, name, rect, colour):
    dpr = painter.device().devicePixelRatioF()
    rect = QRectF(rect)
    painter.drawPixmap(rect.topLeft(), _icon(name, round(rect.width()), QColor(colour).name(), dpr))


def _palette(t):
    p = QPalette()
    for role, value in (
        (QPalette.Window, t.bg), (QPalette.WindowText, t.text), (QPalette.Base, t.surface),
        (QPalette.AlternateBase, t.raised), (QPalette.Text, t.text), (QPalette.Button, t.raised),
        (QPalette.ButtonText, t.text), (QPalette.Highlight, t.text), (QPalette.HighlightedText, t.bg),
        (QPalette.ToolTipBase, t.text), (QPalette.ToolTipText, t.bg), (QPalette.PlaceholderText, t.text3),
    ):
        p.setColor(role, QColor(value))
    return p


def _stylesheet(t):
    return f"""
    * {{ outline: none; }}
    QToolTip {{ background: {t.text}; color: {t.bg}; border: 0; padding: 6px 8px;
        font-family: "Portal Text"; font-size: {SMALL}px; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: 0; }}

    QLineEdit, QComboBox {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.field};
        border-radius: {RADIUS}px; padding: 0 11px; min-height: {CONTROL - 2}px; font-size: {BODY}px;
        selection-background-color: {t.text}; selection-color: {t.bg}; }}
    QLineEdit:hover, QComboBox:hover {{ border-color: {t.text2}; }}
    QLineEdit:focus, QComboBox:focus, QComboBox:on {{ border: 2px solid {t.text}; padding: 0 10px;
        min-height: {CONTROL - 4}px; }}
    QLineEdit[invalid="true"], QComboBox[invalid="true"] {{ border-color: {t.danger}; }}
    QLineEdit:disabled, QComboBox:disabled {{ color: {t.text3}; border-color: {t.line}; background: {t.raised}; }}
    QComboBox::drop-down {{ border: 0; width: 28px; }}
    QComboBox::down-arrow {{ image: none; }}

    QAbstractItemView#popup {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.field};
        padding: 4px; font-size: {BODY}px; }}
    QAbstractItemView#popup::item {{ min-height: 32px; padding: 0 8px; border-radius: 4px; color: {t.text}; }}
    QAbstractItemView#popup::item:hover, QAbstractItemView#popup::item:selected {{
        background: {t.raised}; color: {t.text}; }}

    QMenu {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.field}; padding: 4px;
        font-size: {BODY}px; }}
    QMenu::item {{ padding: 8px 28px 8px 12px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {t.raised}; }}
    QMenu::item:disabled {{ color: {t.text3}; padding-top: 10px; padding-bottom: 4px; }}
    QMenu::separator {{ height: 1px; background: {t.line}; margin: 4px 8px; }}

    QTableView {{ background: {t.surface}; border: 0; }}
    QHeaderView {{ background: {t.surface}; border: 0; }}

    QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t.field}; border-radius: 3px; min-height: 32px;
        margin: 2px 3px; }}
    QScrollBar::handle:vertical:hover {{ background: {t.text2}; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
        background: transparent; border: 0; height: 0; width: 0; }}
    QScrollBar:horizontal {{ height: 0; }}
    """
