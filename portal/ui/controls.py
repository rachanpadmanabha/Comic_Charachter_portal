"""Shared controls. Each one has hover, pressed, keyboard-focus and disabled states."""
from PyQt5.QtCore import QEvent, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QHBoxLayout, QLabel,
                             QLineEdit, QListView, QSizePolicy, QVBoxLayout, QWidget)

from .. import motion
from ..theme import BODY, CONTROL, RADIUS, SMALL, TITLE, draw_icon, font, mix, theme

_KEYBOARD = (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)


class Label(QLabel):
    """Text in one of the three text colours that follows theme changes."""

    def __init__(self, text="", size=BODY, face="Text", tone="text", wrap=False):
        super().__init__(text)
        self.tone = tone
        self.setFont(font(size, face))
        self.setWordWrap(wrap)
        self.setTextFormat(Qt.PlainText)
        theme.changed.connect(self._recolour)
        self._recolour()

    def _recolour(self):
        # A stylesheet rule keeps the colour through application-wide stylesheet changes.
        self.setStyleSheet(f"color: {getattr(theme.t, self.tone)}; background: transparent;")

    def set_tone(self, tone):
        self.tone = tone
        self._recolour()


class Pressable(QAbstractButton):
    """Base for painted buttons: tracks hover and press, and rings only on keyboard focus."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.setText(text)
        self.setAccessibleName(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.hover = motion.Tween(self, motion.HOVER)
        self.press = motion.Tween(self, motion.PRESS)
        self.ringed = False
        self.pressed.connect(lambda: self.press.to(1, animate=not self.ringed))
        self.released.connect(lambda: self.press.to(0, animate=not self.ringed))
        theme.changed.connect(self.update)

    def enterEvent(self, event):
        self.hover.to(1 if self.isEnabled() else 0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hover.to(0)
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.ringed = event.reason() in _KEYBOARD
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        self.ringed = False
        super().focusOutEvent(event)
        self.update()

    def mousePressEvent(self, event):
        self.ringed = False
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.ringed = True
            self.click()
        else:
            super().keyPressEvent(event)

    def begin(self):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        if self.press.value:
            k, c = 1 - 0.03 * self.press.value, QRectF(self.rect()).center()
            p.translate(c)
            p.scale(k, k)
            p.translate(-c)
        return p

    def ring(self, p, rect=None, radius=RADIUS, colour=None):
        if self.ringed:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(colour or theme.t.text), 2))
            p.drawRoundedRect(QRectF(rect or self.rect()).adjusted(1, 1, -1, -1), radius, radius)


class Button(Pressable):
    """kind: primary (one per area), secondary, or ghost for toolbars and icons."""

    def __init__(self, text="", icon=None, kind="secondary", tip=None, parent=None):
        super().__init__(text, parent)
        self.icon_name, self.kind, self.active = icon, kind, False
        self.setFont(font(BODY, "Medium"))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        if tip:
            self.setToolTip(tip)
            self.setAccessibleName(text or tip)

    def sizeHint(self):
        if not self.text():
            return QSize(CONTROL, CONTROL)
        w = QFontMetricsF(self.font()).horizontalAdvance(self.text())
        return QSize(round(w) + (56 if self.icon_name else 32), CONTROL)

    def paintEvent(self, _event):
        t, p, h = theme.t, self.begin(), self.hover.value
        rect = QRectF(self.rect()).adjusted(3, 3, -3, -3) if self.ringed else QRectF(self.rect())
        if self.kind == "primary":
            fill, ink = mix(t.primary, t.bg, 0.14 * h), QColor(t.on_primary)
        elif self.kind == "secondary":
            fill, ink = mix(t.raised, t.text, 0.08 * h), QColor(t.text)
        else:
            lit = max(h, float(self.active))
            fill, ink = QColor(t.text), mix(t.text2, t.text, lit)
            fill.setAlphaF(0.08 * lit)
        if not self.isEnabled():
            fill, ink = QColor(t.raised), QColor(t.text3)
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(rect, RADIUS, RADIUS)
        p.setPen(ink)
        p.setFont(self.font())
        cy = rect.center().y()
        if self.icon_name and not self.text():
            draw_icon(p, self.icon_name, QRectF(rect.center().x() - 9, cy - 9, 18, 18), ink)
        elif self.icon_name:
            draw_icon(p, self.icon_name, QRectF(rect.x() + 12, cy - 8, 16, 16), ink)
            p.drawText(rect.adjusted(36, 0, -8, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        else:
            p.drawText(rect, Qt.AlignCenter, self.text())
        self.ring(p, radius=RADIUS + 2)


class Link(Pressable):
    """Inline text that goes somewhere. The underline appears on hover and focus."""

    def __init__(self, text="", size=BODY):
        super().__init__(text)
        self.setFont(font(size))
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

    def sizeHint(self):
        fm = QFontMetricsF(self.font())
        return QSize(round(fm.horizontalAdvance(self.text())) + 5, 28)

    def minimumSizeHint(self):
        return QSize(40, 28)

    def paintEvent(self, _event):
        p, t = self.begin(), theme.t
        fm = QFontMetricsF(self.font())
        text = fm.elidedText(self.text(), Qt.ElideRight, self.width() - 4)
        p.setFont(self.font())
        p.setPen(QColor(t.text))
        p.drawText(QRectF(0, 0, self.width(), self.height()), Qt.AlignVCenter, text)
        y = self.height() / 2 + fm.height() / 2 - 1
        p.setPen(QPen(mix(t.field, t.text, self.hover.value), 1))
        p.drawLine(QRectF(0, y, fm.horizontalAdvance(text), 0).topLeft(),
                   QRectF(0, y, fm.horizontalAdvance(text), 0).topRight())
        self.ring(p, radius=4)


class _Segment(Pressable):
    def __init__(self, text):
        super().__init__(text)
        self.count = None
        self.setCheckable(True)
        self.setFont(font(BODY, "Medium"))

    def sizeHint(self):
        fm = QFontMetricsF(self.font())
        w = fm.horizontalAdvance(self.text())
        if self.count is not None:
            w += fm.horizontalAdvance(str(self.count)) + 6
        return QSize(round(w) + 24, CONTROL - 6)

    def minimumSizeHint(self):
        return QSize(44, CONTROL - 6)

    def paintEvent(self, _event):
        p, t = self.begin(), theme.t
        fm = QFontMetricsF(self.font())
        p.setFont(self.font())
        count = "" if self.count is None else str(self.count)
        need = fm.horizontalAdvance(self.text()) + (fm.horizontalAdvance(count) + 6 if count else 0)
        if need > self.width() - 8:  # drop the count before clipping the word
            count, need = "", fm.horizontalAdvance(self.text())
        x = (self.width() - need) / 2
        p.setPen(QColor(t.text) if self.isChecked() else mix(t.text2, t.text, self.hover.value))
        p.drawText(QRectF(x, 0, self.width(), self.height()), Qt.AlignVCenter, self.text())
        if count:
            p.setPen(QColor(t.text3))
            p.drawText(QRectF(x + need - fm.horizontalAdvance(count), 0, 60, self.height()),
                       Qt.AlignVCenter, count)
        self.ring(p, radius=RADIUS - 2)


class Segmented(QWidget):
    """A small set of exclusive choices. The marker slides on click and jumps on keys."""

    changed = pyqtSignal(str)

    def __init__(self, options, name):
        super().__init__()
        self.setAccessibleName(name)
        self.setFixedHeight(CONTROL)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self._x = motion.Tween(self, motion.MOVE)
        self._w = motion.Tween(self, motion.MOVE)
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(0)
        self.group, self.buttons = QButtonGroup(self), {}
        for key, label in options:
            b = _Segment(label)
            self.group.addButton(b)
            self.buttons[key] = b
            row.addWidget(b, 1)
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
        self.value = options[0][0]
        self.buttons[self.value].setChecked(True)
        self._settled = False
        theme.changed.connect(self.update)

    def _pick(self, key):
        animate = not self.buttons[key].ringed
        if key != self.value:
            self.select(key, animate)
            self.changed.emit(key)

    def select(self, key, animate=False):
        self.value = key
        self.buttons[key].setChecked(True)
        self._place(animate)

    def set_counts(self, counts):
        for key, count in counts.items():
            self.buttons[key].count = count
            self.buttons[key].updateGeometry()
            self.buttons[key].update()

    def _place(self, animate):
        g = self.buttons[self.value].geometry()
        self._x.to(g.x(), animate)
        self._w.to(g.width(), animate)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, lambda: self._place(False))

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, lambda: self._place(False))

    def paintEvent(self, _event):
        p, t = QPainter(self), theme.t
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t.track if t.name == "light" else t.surface))
        p.drawRoundedRect(QRectF(self.rect()), RADIUS, RADIUS)
        p.setBrush(QColor(t.surface if t.name == "light" else t.track))
        p.drawRoundedRect(QRectF(self._x.value, 3, self._w.value, self.height() - 6), RADIUS - 2, RADIUS - 2)


def claims_escape(event):
    """True for the event Qt sends to ask whether Esc belongs to this field or to the window."""
    return event.type() == QEvent.ShortcutOverride and event.key() == Qt.Key_Escape


class SearchField(QLineEdit):
    def __init__(self, placeholder):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setAccessibleName(placeholder)
        self.setTextMargins(22, 0, 24, 0)
        self._clear = Button(icon="x", kind="ghost", tip="Clear search", parent=self)
        self._clear.setFixedSize(28, 28)
        self._clear.setCursor(Qt.PointingHandCursor)
        self._clear.hide()
        self._clear.clicked.connect(lambda: (self.clear(), self.setFocus()))
        self.textChanged.connect(lambda s: self._clear.setVisible(bool(s)))
        theme.changed.connect(self.update)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._clear.move(self.width() - 32, (self.height() - 28) // 2)

    def event(self, event):
        if claims_escape(event) and self.text():
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.text():
            self.clear()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        draw_icon(p, "search", QRectF(11, self.height() / 2 - 8, 16, 16), theme.t.text3)


class Select(QComboBox):
    """A combo box that draws its own chevron and never changes value by accident on scroll."""

    def __init__(self):
        super().__init__()
        view = QListView()
        view.setObjectName("popup")
        self.setView(view)
        self.setMaxVisibleItems(12)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        draw_icon(p, "chevron-down", QRectF(self.width() - 27, self.height() / 2 - 8, 16, 16), theme.t.text2)


class Field(QWidget):
    """A label, a control, and room for the reason a value was not accepted."""

    def __init__(self, label, control, hint=""):
        super().__init__()
        self.control, self._hint = control, hint
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        caption = Label(label, SMALL, "Medium", "text2")
        caption.setBuddy(control)
        control.setAccessibleName(label)
        self.note = Label(hint, SMALL, tone="text3", wrap=True)
        box.addWidget(caption)
        box.addWidget(control)
        box.addWidget(self.note)
        self.note.setVisible(bool(hint))
        changed = control.currentIndexChanged if isinstance(control, QComboBox) else control.textChanged
        changed.connect(lambda *_: self.set_error(""))

    def set_error(self, message):
        self.note.set_tone("danger" if message else "text3")
        self.note.setText(message or self._hint)
        self.note.setVisible(bool(message or self._hint))
        self.control.setProperty("invalid", bool(message))
        self.control.setAccessibleDescription(message or self._hint)
        self.control.style().unpolish(self.control)
        self.control.style().polish(self.control)


class Message(QWidget):
    """Empty and error states: what happened, what to do, and a way to do it."""

    action = pyqtSignal()

    def __init__(self):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 24, 24, 24)
        box.setSpacing(6)
        box.addStretch(2)
        self.title = Label("", TITLE, "Semibold", wrap=True)
        self.body = Label("", BODY, tone="text2", wrap=True)
        self.body.setMaximumWidth(460)
        self.body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.button = Button("", kind="secondary")
        self.button.clicked.connect(self.action)
        box.addWidget(self.title)
        box.addWidget(self.body)
        box.addSpacing(12)
        box.addWidget(self.button, 0, Qt.AlignLeft)
        box.addStretch(3)

    def show_message(self, title, body, action=None):
        self.title.setText(title)
        self.body.setText(body)
        self.button.setVisible(bool(action))
        if action:
            self.button.setText(action)
            self.button.setAccessibleName(action)
            self.button.updateGeometry()


class Skeleton(QWidget):
    """The shape of the rows that are on their way."""

    WIDTHS = ((0.13, 0.16, 0.12, 0.05, 0.10), (0.10, 0.11, 0.14, 0.05, 0.08), (0.15, 0.13, 0.10, 0.05, 0.12))

    def paintEvent(self, _event):
        p, t = QPainter(self), theme.t
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(t.surface))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t.track))
        for row in range(self.height() // 40 + 1):
            for col, w in enumerate(self.WIDTHS[row % 3]):
                p.drawRoundedRect(QRectF(24 + col * self.width() * 0.2, row * 40 + 15, w * self.width(), 10), 3, 3)


class Toast(QWidget):
    """Short confirmation above the page's bottom edge. Stays while the pointer is on it."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self._text, self._icon = "", "circle-check"
        self._in = motion.Tween(self, 200, on_change=self._move)
        self._timer = QTimer(self, singleShot=True, timeout=self._leave)
        self.hide()

    def say(self, text, ok=True):
        self._text, self._icon = text, "circle-check" if ok else "circle-alert"
        fm = QFontMetricsF(font(BODY, "Medium"))
        width = min(round(fm.horizontalAdvance(text)) + 60, self.parent().width() - 32)
        self.resize(width, 44)
        self.setAccessibleName(text)
        self.show()
        self.raise_()
        self._in.to(1)
        self._move()
        self._timer.start(3200 if ok else 6000)

    def _leave(self):
        self._in.to(0)

    def _move(self):
        host = self.parent()
        lift = 24 + getattr(host, "bottom_inset", 0)
        # Forms keep their buttons on the left, so a wide window shows this on the right.
        spare = host.width() - self.width()
        self.move(spare // 2 if host.width() < 720 else spare - 24,
                  round(host.height() - self.height() - lift + 16 * (1 - self._in.value)))
        self.update()
        if self._in.value == 0 and self._in.target == 0:
            self.hide()

    def enterEvent(self, _event):
        self._timer.stop()

    def leaveEvent(self, _event):
        self._timer.start(1200)

    def paintEvent(self, _event):
        p, t = QPainter(self), theme.t
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self._in.value)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t.primary))
        p.drawRoundedRect(QRectF(self.rect()), RADIUS, RADIUS)
        draw_icon(p, self._icon, QRectF(14, 13, 18, 18), t.on_primary)
        f = font(BODY, "Medium")
        p.setFont(f)
        p.setPen(QColor(t.on_primary))
        text = QFontMetricsF(f).elidedText(self._text, Qt.ElideRight, self.width() - 54)
        p.drawText(QRectF(42, 0, self.width() - 50, self.height()), Qt.AlignVCenter, text)


def slanted(rect, left=0.0, right=0.0):
    """A rectangle whose left and/or right edge leans like the gutter in the Versus artwork."""
    path = QPainterPath()
    path.moveTo(rect.left() + left, rect.top())
    path.lineTo(rect.right(), rect.top())
    path.lineTo(rect.right() - right, rect.bottom())
    path.lineTo(rect.left(), rect.bottom())
    path.closeSubpath()
    return path

