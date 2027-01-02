"""Artwork panels: the comic-page home board and the band at the top of each page."""
from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF, QRegion
from PyQt5.QtWidgets import QSizePolicy, QWidget

from .. import motion
from ..art import Crop, library
from ..theme import BODY, DARK, DISPLAY, HERO, INK, PAPER, SLANT, TITLE, font, mix, theme
from .controls import Pressable, slanted

GUTTER = 8


class Panel(Pressable):
    """One comic panel. The mask runs down the middle of the gutter, so neighbouring
    panels never steal each other's clicks and the drawn edge stays smooth."""

    def __init__(self, title, universe, art, focus, parent):
        super().__init__(title, parent)
        self.universe, self.crop, self.note = universe, Crop(art, focus), ""
        self.lean_left = self.lean_right = 0.0
        self.big = self.noted = True
        self.zoom = motion.Tween(self, 300)
        library.ready.connect(self._arrived)

    def _arrived(self, name, _image):
        if name == self.crop.name:
            self.update()

    def set_note(self, note):
        self.note = note
        self.setAccessibleName(f"{self.text()}, {note}" if note else self.text())
        self.parent().settle_notes()

    def place(self, rect, lean_left, lean_right, big):
        """rect is the space between gutter centres. A lean means that side is slanted."""
        lean = SLANT * rect.height()
        self.big, self.lean_left, self.lean_right = big, lean * lean_left, lean * lean_right
        outer = rect.adjusted(0, 0, self.lean_right, 0)
        self.setGeometry(outer.toAlignedRect())
        self.setMask(QRegion(self._polygon(0).toPolygon()))

    def note_fits(self):
        name = QFontMetricsF(font(DISPLAY if self.big else TITLE + 4, "Display"))
        note = QFontMetricsF(font(BODY, "Medium"))
        room = self.width() - self.lean_right - SLANT * (56 if self.big else 44) - 8
        return name.horizontalAdvance(self.text()) + 32 + 12 + note.horizontalAdvance(self.note) < room

    def _polygon(self, inset):
        w, h = self.width(), self.height()
        left, right = self.lean_left, self.lean_right
        return QPolygonF([
            QPointF(left + (inset if left else 0), 0),
            QPointF(w - (inset if right else 0), 0),
            QPointF(w - right - (inset if right else 0), h),
            QPointF(inset if left else 0, h),
        ])

    def enterEvent(self, event):
        self.zoom.to(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.zoom.to(0)
        super().leaveEvent(event)

    def paintEvent(self, _event):
        p = self.begin()
        shape = QPainterPath()
        shape.addPolygon(self._polygon(GUTTER / 2))
        shape.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1B1C20"))
        p.drawPath(shape)
        p.save()
        p.setClipPath(shape)
        self.crop.draw(p, QRectF(self.rect()), 1 + 0.04 * self.zoom.value)
        p.restore()
        # setClipPath is not antialiased, so the edge is redrawn in the gutter colour.
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(theme.t.bg), 2))
        p.drawPath(shape)
        self._caption(p)
        if self.ringed:
            ring = QPainterPath()
            ring.addPolygon(self._polygon(GUTTER / 2 + 6))
            ring.closeSubpath()
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(INK, 6))
            p.drawPath(ring)
            p.setPen(QPen(PAPER, 3))
            p.drawPath(ring)

    def _caption(self, p):
        name_font, note_font = font(DISPLAY if self.big else TITLE + 4, "Display"), font(BODY, "Medium")
        name = QFontMetricsF(name_font)
        gap, height = 12, 56 if self.big else 44
        x = (GUTTER / 2 if self.lean_left else 0)
        width = name.horizontalAdvance(self.text()) + 32
        with_note = bool(self.note) and self.noted
        if with_note:
            width += QFontMetricsF(note_font).horizontalAdvance(self.note) + gap
        lean = SLANT * height
        box = QRectF(x, self.height() - height, width + lean, height)
        p.setPen(Qt.NoPen)
        # Hovering inks the caption in the universe's colour. Versus and Teams have none.
        accent = DARK.universe(self.universe) if self.universe else mix(PAPER, INK, 0.18)
        p.setBrush(QBrush(mix(PAPER, accent, max(self.hover.value, float(self.ringed)))))
        start = SLANT * height if self.lean_left else 0
        p.drawPath(slanted(box, left=start, right=lean))
        p.setPen(QColor("#050506"))
        p.setFont(name_font)
        base = box.y() + (height + name.capHeight()) / 2
        tx = box.x() + 16
        p.drawText(QPointF(tx, base), self.text())
        if with_note:
            p.setFont(note_font)
            p.drawText(QPointF(tx + name.horizontalAdvance(self.text()) + gap, base), self.note)


class Board(QWidget):
    """The home page: six panels laid out as a comic page that reflows with the window."""

    chosen = pyqtSignal(str)

    # Each row is (share of height, [(panel, share of width), ...]).
    WIDE = ((0.55, (("marvel", 0.40), ("versus", 0.60))),
            (0.45, (("dc", 0.29), ("anime", 0.21), ("manhwa", 0.21), ("teams", 0.29))))
    TALL = ((0.26, (("versus", 1.0),)),
            (0.25, (("marvel", 0.52), ("dc", 0.48))),
            (0.25, (("anime", 0.57), ("manhwa", 0.43))),
            (0.24, (("teams", 1.0),)))

    def __init__(self, panels):
        super().__init__()
        self.panels, self.rows = {}, []
        for key, title, universe, art, focus in panels:
            panel = Panel(title, universe, art, focus, self)
            panel.clicked.connect(lambda _=False, k=key: self.chosen.emit(k))
            self.panels[key] = panel
        theme.changed.connect(self.update)

    def minimumSizeHint(self):
        # The width must not depend on the current layout, or a wide board could never become a tall one.
        return QSize(320, 640 if self.width() < 720 else 440)

    def settle_notes(self):
        """Within a row either every caption carries its note or none does."""
        for row in self.rows:
            fits = all(panel.note_fits() for panel in row)
            for panel in row:
                panel.noted = fits
                panel.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        tall = w < 720
        self.setMinimumHeight(640 if tall else 440)
        y, order = 0.0, []
        rows = self.TALL if tall else self.WIDE
        for r, (share, cells) in enumerate(rows):
            row_h = h * share
            x = 0.0
            for c, (key, portion) in enumerate(cells):
                first, last = c == 0, c == len(cells) - 1
                half = SLANT * row_h / 2
                left = x - (0 if first else half)
                right = x + portion * w - (0 if last else half)
                top = y + (GUTTER / 2 if r else 0)
                bottom = y + row_h - (GUTTER / 2 if r < len(rows) - 1 else 0)
                rect = QRectF(left, top, right - left, bottom - top)
                self.panels[key].place(rect, not first, not last, big=not tall and r == 0 or (tall and len(cells) == 1))
                x += portion * w
                order.append(self.panels[key])
            y += row_h
        self.rows = [[self.panels[key] for key, _ in cells] for _, cells in rows]
        self.settle_notes()
        for a, b in zip(order, order[1:]):
            QWidget.setTabOrder(a, b)


class Masthead(QWidget):
    """Page title on plain ground, artwork beside it behind the slanted gutter."""

    def __init__(self, title, art, focus, share=0.58):
        super().__init__()
        self.title, self.note, self.side = title, "", 0
        self.crop, self.share = Crop(art, focus), share
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(152)
        self.setAccessibleName(title)
        library.ready.connect(self._arrived)
        theme.changed.connect(self.update)

    def _arrived(self, name, _image):
        if name == self.crop.name:
            self.update()

    def set_note(self, note):
        self.note = note
        self.setAccessibleDescription(note)
        self.update()

    def set_side(self, side):
        """Indent the title to match content that is centred in a very wide window."""
        if side != self.side:
            self.side = side
            self.update()

    def paintEvent(self, _event):
        p, t = QPainter(self), theme.t
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(t.surface))
        lean = SLANT * h
        x = w * (1 - (min(self.share, 0.5) if w < 720 else self.share))
        area = QRectF(x, 0, w - x, h)
        shape = slanted(area, left=lean)
        p.save()
        p.setClipPath(shape)
        p.fillRect(area, QColor("#1B1C20"))
        self.crop.draw(p, area)
        p.restore()
        p.setPen(QPen(QColor(t.surface), 2))
        p.drawLine(QPointF(x + lean, 0), QPointF(x, h))

        margin = self.side + (16 if w < 720 else 24)
        size = HERO if h > 120 else 40
        face = font(size, "Display")
        while QFontMetricsF(face).horizontalAdvance(self.title) > x - margin - 8 and size > 24:
            size -= 2
            face = font(size, "Display")
        fm = QFontMetricsF(face)
        block = fm.capHeight() + 12 + 16
        base = (h - block) / 2 + fm.capHeight()
        p.setFont(face)
        p.setPen(QColor(t.text))
        p.drawText(QPointF(margin - 1, base), self.title)
        p.setFont(font(BODY))
        p.setPen(QColor(t.text2))
        # The gutter slants away from the note, so the room is measured at its own height.
        y = base + 12 + 14
        room = x + lean * (1 - y / h) - margin - 6
        note = QFontMetricsF(font(BODY)).elidedText(self.note, Qt.ElideRight, room)
        p.drawText(QPointF(margin, y), note)

