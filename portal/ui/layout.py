"""Layout helpers shared by the pages."""
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QFrame, QScrollArea, QStackedLayout, QWidget

from ..store import store
from ..theme import theme
from .controls import Message, Skeleton

SPLIT = 920  # below this a page shows its list or its details, not both
WIDEST = 1680  # past this, content stops stretching and centres


class Surface(QWidget):
    """Flat ground with a hairline on the named edges. The portal has no cards."""

    def __init__(self, *lines):
        super().__init__()
        self.lines = lines
        theme.changed.connect(self.update)

    def paintEvent(self, _event):
        p, w, h = QPainter(self), self.width(), self.height()
        p.fillRect(self.rect(), QColor(theme.t.surface))
        p.setPen(QColor(theme.t.line))
        for line in self.lines:
            p.drawLine(*{"left": (0, 0, 0, h), "right": (w - 1, 0, w - 1, h),
                         "top": (0, 0, w, 0), "bottom": (0, h - 1, w, h - 1)}[line])


class Scroll(QScrollArea):
    def __init__(self, inner):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWidget(inner)


class Loaded(Surface):
    """Shows its content once the library is in, a skeleton if that takes a moment,
    and an explanation with a retry if it fails."""

    def __init__(self, content):
        super().__init__()
        self.stack = QStackedLayout(self)
        self.content, self.skeleton, self.message = content, Skeleton(), Message()
        for w in (content, self.skeleton, self.message):
            self.stack.addWidget(w)
        self.message.action.connect(store.load)
        self._blank = QWidget()
        self.stack.addWidget(self._blank)
        store.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        if store.error:
            self.message.show_message(store.error.title, store.error.detail, "Try again")
            self.stack.setCurrentWidget(self.message)
        elif store.library:
            self.stack.setCurrentWidget(self.content)
        else:
            # A local database answers in well under this, so most people never see bones.
            self.stack.setCurrentWidget(self._blank)
            QTimer.singleShot(150, self._bones)

    def _bones(self):
        if store.loading and not store.library:
            self.stack.setCurrentWidget(self.skeleton)


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())
