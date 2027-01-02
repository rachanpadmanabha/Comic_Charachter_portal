"""The window: navigation, page switching, and what changes with the window's size."""
import importlib.util
import sys

from PyQt5.QtCore import QPoint, QProcess, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetricsF, QIcon, QKeySequence, QPainter, QPixmap
from PyQt5.QtWidgets import (QAction, QButtonGroup, QDialog, QHBoxLayout, QMenu, QSizePolicy,
                             QStackedWidget, QVBoxLayout, QWidget)

from . import motion
from .catalog import BY_KEY, UNIVERSES
from .config import GAME, ROOT, database
from .pages.admin import AdminPage
from .pages.browse import RosterPage, TeamsPage
from .pages.home import HomePage
from .pages.versus import VersusPage
from .store import store
from .theme import BODY, LEAD, TITLE, draw_icon, font, mix, theme
from .ui.controls import Button, Label, Pressable, Toast
from .ui.layout import Surface

COMPACT = 720
NAV = tuple((u.key, u.name) for u in UNIVERSES) + (("teams", "Teams"), ("versus", "Versus"))


class Mark(Pressable):
    """The portal's little monster and its name. Goes home."""

    def __init__(self):
        super().__init__("Comic Character Portal")
        self.setAccessibleName("Comic Character Portal, home")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.short = False
        self._monster = QPixmap(str(ROOT / "monster.png"))
        self._tinted = {}

    def set_short(self, short):
        self.short = short
        self.updateGeometry()

    def sizeHint(self):
        w = QFontMetricsF(font(LEAD + 4, "Display")).horizontalAdvance(self.text())
        return QSize(44 if self.short else round(w) + 54, 40)

    def paintEvent(self, _event):
        p, t = self.begin(), theme.t
        key = (t.name, self.devicePixelRatioF())
        if key not in self._tinted:
            size = round(28 * key[1])
            pix = self._monster.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            tint = QPainter(pix)
            tint.setCompositionMode(QPainter.CompositionMode_SourceIn)
            tint.fillRect(pix.rect(), QColor(t.text))
            tint.end()
            pix.setDevicePixelRatio(key[1])
            self._tinted[key] = pix
        p.drawPixmap(8, 6, self._tinted[key])
        if not self.short:
            p.setFont(font(LEAD + 4, "Display"))
            p.setPen(QColor(t.text))
            p.drawText(QRectF(44, 0, self.width(), self.height() - 1), Qt.AlignVCenter, self.text())
        self.ring(p)


class Tab(Pressable):
    """A navigation item: text in the top bar, icon over text in the bottom bar."""

    def __init__(self, key, label, icon=None):
        super().__init__(label)
        self.key, self.icon_name, self.tight = key, icon, False
        self.setCheckable(True)
        self.setFont(font(BODY + (0 if icon else 1), "Medium"))
        self.setSizePolicy(QSizePolicy.Expanding if icon else QSizePolicy.Fixed, QSizePolicy.Expanding)

    def sizeHint(self):
        w = QFontMetricsF(self.font()).horizontalAdvance(self.text())
        return QSize(round(w) + (18 if self.tight else 28), 56)

    def paintEvent(self, _event):
        p, t = self.begin(), theme.t
        ink = QColor(t.text) if self.isChecked() else mix(t.text2, t.text, self.hover.value)
        p.setPen(ink)
        if self.icon_name:
            draw_icon(p, self.icon_name, QRectF(self.width() / 2 - 10, 9, 20, 20), ink)
            p.setFont(font(12, "Medium"))
            p.drawText(QRectF(0, 32, self.width(), 16), Qt.AlignCenter, self.text())
        else:
            p.setFont(self.font())
            p.drawText(QRectF(self.rect()), Qt.AlignCenter, self.text())
        self.ring(p, QRectF(self.rect()).adjusted(2, 8, -2, -8))


class TopBar(Surface):
    chosen = pyqtSignal(str)

    def __init__(self):
        super().__init__("bottom")
        self.setFixedHeight(56)
        self.mark = Mark()
        self.mark.clicked.connect(lambda: self.chosen.emit("home"))
        self.tabs, self.group = {}, QButtonGroup(self)
        self.row = QHBoxLayout(self)
        self.row.setSpacing(0)
        self.row.addWidget(self.mark)
        self.row.addSpacing(16)
        for key, label in NAV:
            tab = Tab(key, label)
            tab.clicked.connect(lambda _=False, k=key: self.chosen.emit(k))
            self.group.addButton(tab)
            self.tabs[key] = tab
            self.row.addWidget(tab)
        self.row.addStretch(1)
        self.play = Button(icon="gamepad-2", kind="ghost", tip="Bored? Play Space Invaders")
        self.look = Button(icon="sun", kind="ghost", tip="Switch to light theme")
        self.about = Button(icon="info", kind="ghost", tip="About")
        self.admin = Button("Admin", "lock", "ghost")
        self.more = Button(icon="ellipsis", kind="ghost", tip="More")
        for b in (self.play, self.look, self.about, self.admin, self.more):
            self.row.addWidget(b)
            self.row.addSpacing(2)
        self._x, self._w = motion.Tween(self, motion.MOVE), motion.Tween(self, motion.MOVE)
        self._shown = None
        theme.changed.connect(self._theme)
        self._theme()

    def _theme(self):
        dark = theme.t.name == "dark"
        self.look.icon_name = "sun" if dark else "moon"
        self.look.setToolTip(f"Switch to {'light' if dark else 'dark'} theme")
        self.look.setAccessibleName(self.look.toolTip())
        self.look.update()

    def set_current(self, key, animate):
        came_from_nowhere = self._shown is None
        self._shown = key if key in self.tabs else None
        self.group.setExclusive(False)
        for k, tab in self.tabs.items():
            tab.setChecked(k == key)
        self.group.setExclusive(self._shown is not None)
        self._place(animate and not came_from_nowhere)

    def _place(self, animate):
        if self._shown:
            g = self.tabs[self._shown].geometry()
            self._x.to(g.x() + 10, animate)
            self._w.to(g.width() - 20, animate)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.width()
        compact = w < COMPACT
        self.row.setContentsMargins(8 if compact else 16, 0, 8 if compact else 16, 0)
        # The name gives way before any destination does.
        self.mark.set_short(COMPACT <= w < 1100)
        for tab in self.tabs.values():
            tab.tight = w < 860
            tab.setVisible(not compact)
            tab.updateGeometry()
        for b in (self.play, self.look, self.about, self.admin):
            b.setVisible(not compact)
        self.more.setVisible(compact)
        self.row.activate()
        self._place(False)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._shown and self.width() >= COMPACT:
            p = QPainter(self)
            colour = theme.t.universe(self._shown) if self._shown in BY_KEY else QColor(theme.t.text)
            p.fillRect(QRectF(self._x.value, self.height() - 3, self._w.value, 3), colour)


class BottomBar(Surface):
    """Thumb-reach navigation for narrow windows. The universes share one destination."""

    chosen = pyqtSignal(str)
    ITEMS = (("home", "Home", "house"), ("browse", "Characters", "book-open"),
             ("teams", "Teams", "users"), ("versus", "Versus", "swords"))

    def __init__(self):
        super().__init__("top")
        self.setFixedHeight(56)
        self.tabs, self.group = {}, QButtonGroup(self)
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 0, 4, 0)
        row.setSpacing(0)
        for key, label, icon in self.ITEMS:
            tab = Tab(key, label, icon)
            tab.clicked.connect(lambda _=False, k=key: self.chosen.emit(k))
            self.group.addButton(tab)
            self.tabs[key] = tab
            row.addWidget(tab, 1)

    def set_current(self, key):
        key = "browse" if key in BY_KEY else key
        self.group.setExclusive(False)
        for k, tab in self.tabs.items():
            tab.setChecked(k == key)
        self.group.setExclusive(key in self.tabs)


class About(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("About")
        self.setModal(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 24, 24, 20)
        box.setSpacing(8)
        box.addWidget(Label("Comic Character Portal", TITLE, "Semibold"))
        text = Label("Characters from comics, anime and manhwa in one place, organised by publisher, "
                     "with their stats and the connections between them.", BODY, wrap=True)
        text.setFixedWidth(360)
        box.addWidget(text)
        cfg = database()
        lib = store.library
        held = (f"{len(lib.characters)} characters and {len(lib.teams)} teams, "
                if lib else "Not connected. Looking for ")
        where = Label(f"{held}{'from' if lib else ''} the \"{cfg['database']}\" database at "
                      f"{cfg['host']}:{cfg['port']}.".replace("  ", " "), BODY, tone="text2", wrap=True)
        where.setFixedWidth(360)
        box.addWidget(where)
        box.addSpacing(12)
        close = Button("Close", kind="secondary")
        close.clicked.connect(self.accept)
        box.addWidget(close, 0, Qt.AlignRight)
        self.setSizeGripEnabled(False)
        box.setSizeConstraint(box.SetFixedSize)

    def paintEvent(self, _event):
        QPainter(self).fillRect(self.rect(), QColor(theme.t.surface))


class PortalWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Comic Character Portal")
        self.setWindowIcon(QIcon(str(ROOT / "home.png")))
        self.setMinimumSize(360, 540)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.top, self.bottom, self.stack = TopBar(), BottomBar(), QStackedWidget()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.top)
        box.addWidget(self.stack, 1)
        box.addWidget(self.bottom)
        self.toast = Toast(self)
        self.pages, self.key, self.universe = {}, None, UNIVERSES[0].key

        self.top.chosen.connect(lambda k: self.go(k, animate=True))
        self.bottom.chosen.connect(lambda k: self.go(self.universe if k == "browse" else k))
        self.top.play.clicked.connect(self.play)
        self.top.look.clicked.connect(theme.toggle)
        self.top.about.clicked.connect(lambda: About(self).exec_())
        self.top.admin.clicked.connect(lambda: self.go("admin"))
        self.top.more.clicked.connect(self._more)
        self._shortcuts()
        theme.changed.connect(self.update)

    # ---- navigation

    def _page(self, key):
        if key not in self.pages:
            page = (HomePage() if key == "home" else TeamsPage() if key == "teams"
                    else VersusPage() if key == "versus" else AdminPage() if key == "admin"
                    else RosterPage(BY_KEY[key]))
            page.go.connect(self.go)
            if key == "admin":
                page.said.connect(self.toast.say)
            self.pages[key] = page
            self.stack.addWidget(page)
            if key == "home":
                page.refresh()
        return self.pages[key]

    def go(self, key, payload=None, animate=False):
        page = self._page(key)
        self.stack.setCurrentWidget(page)
        self.key = key
        if key in BY_KEY:
            self.universe = key
        self.top.set_current(key, animate)
        self.top.admin.active = key == "admin"
        self.top.admin.update()
        self.bottom.set_current(key)
        if payload is not None and hasattr(page, "open"):
            page.open(payload)
        elif hasattr(page, "focus_first") and key in ("admin",):
            page.focus_first()

    def back(self):
        page = self.stack.currentWidget()
        if hasattr(page, "close_detail"):
            page.close_detail()

    def find(self):
        page = self.stack.currentWidget()
        if self.key == "versus":
            page.stage.fields[0].setFocus(Qt.ShortcutFocusReason)
        elif hasattr(page, "search"):
            page.close_detail()
            page.search.setFocus(Qt.ShortcutFocusReason)
            page.search.selectAll()
        else:
            self.go(self.universe)
            self.find()

    def play(self):
        if importlib.util.find_spec("pygame") is None:
            return self.toast.say("The game needs pygame. Run: pip install pygame", ok=False)
        started, _pid = QProcess.startDetached(sys.executable, [str(GAME)], str(ROOT))
        if not started:
            self.toast.say("The game didn't start", ok=False)

    # ---- keys and menus

    def _shortcuts(self):
        def add(keys, slot):
            action = QAction(self)
            action.setShortcuts([QKeySequence(k) for k in keys])
            action.triggered.connect(slot)
            self.addAction(action)
        for n, key in enumerate(("home",) + tuple(k for k, _ in NAV), start=1):
            add([f"Ctrl+{n}"], lambda _=False, k=key: self.go(k))
        add(["Ctrl+Shift+A"], lambda: self.go("admin"))
        add(["Ctrl+F"], self.find)
        add(["F5", "Ctrl+R"], store.load)
        add(["Esc"], self.back)

    def _more(self):
        menu = QMenu(self)
        light = theme.t.name == "dark"
        for text, slot in ((f"{'Light' if light else 'Dark'} theme", theme.toggle),
                           ("Play Space Invaders", self.play), ("Admin", lambda: self.go("admin")),
                           ("About", lambda: About(self).exec_())):
            menu.addAction(text).triggered.connect(lambda _=False, s=slot: s())
        spot = self.top.more.mapToGlobal(self.top.more.rect().bottomRight())
        menu.exec_(spot - QPoint(menu.sizeHint().width(), -4))

    # ---- size

    @property
    def bottom_inset(self):
        return self.bottom.height() if self.bottom.isVisible() else 0

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.bottom.setVisible(self.width() < COMPACT)

    def paintEvent(self, _event):
        QPainter(self).fillRect(self.rect(), QColor(theme.t.bg))

