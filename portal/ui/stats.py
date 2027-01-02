"""Stat bars. Every bar ends in the same slanted cut as the Versus artwork."""
from PyQt5.QtCore import QEvent, QRectF, Qt
from PyQt5.QtGui import QColor, QPainter, QPainterPath
from PyQt5.QtWidgets import QSizePolicy, QToolTip, QWidget

from .. import motion
from ..catalog import STAT_MAX, STATS, TIER_MAX
from ..theme import BODY, LEAD, font, theme

_CUT = 0.45  # horizontal run of the cut, per unit of bar height
TIER = len(STATS) - 1


def _slab(x0, x1, y, h, cut_start=False, cut_end=True):
    """A bar from x0 (baseline) to x1 (data end), growing in either direction."""
    lean = h * _CUT / 2
    a, b = (lean if cut_start else 0), (lean if cut_end else 0)
    path = QPainterPath()
    path.moveTo(x0 + a, y)
    path.lineTo(x1 + b, y)
    path.lineTo(x1 - b, y + h)
    path.lineTo(x0 - a, y + h)
    path.closeSubpath()
    return path


def draw_bar(p, x0, reach, y, h, value, colour, ground):
    """reach is the signed length of 100. Values past 100 fill it and show an axis break."""
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(theme.t.track))
    p.drawPath(_slab(x0, x0 + reach, y, h))
    length = reach * min(value, STAT_MAX) / STAT_MAX
    if abs(length) < 0.5:
        return
    p.setBrush(QColor(colour))
    p.drawPath(_slab(x0, x0 + length, y, h))
    if value > STAT_MAX:
        p.setBrush(QColor(ground))
        for at in (0.88, 0.92):
            x = x0 + reach * at
            p.drawPath(_slab(x, x + (3 if reach > 0 else -3), y, h, cut_start=True))


def draw_pips(p, x0, reach, y, h, value, colour):
    """Tier runs from 1 to 7, so it gets seven marks instead of a share of 100."""
    p.setPen(Qt.NoPen)
    gap = 4 if reach > 0 else -4
    each = (reach - gap * (TIER_MAX - 1)) / TIER_MAX
    for i in range(TIER_MAX):
        x = x0 + i * (each + gap)
        p.setBrush(QColor(theme.t.track))
        p.drawPath(_slab(x, x + each, y, h, cut_start=i > 0))
        full = min(max(value - i, 0), 1)
        if full > 0.02:
            p.setBrush(QColor(colour))
            p.drawPath(_slab(x, x + each * full, y, h, cut_start=i > 0))


def number(value, decimals):
    return f"{value:.1f}" if decimals else str(round(value))


class _Animated(QWidget):
    def __init__(self, count):
        super().__init__()
        self.tweens = [motion.Tween(self, motion.REVEAL) for _ in range(count)]
        theme.changed.connect(self.update)

    def move_to(self, values, animate):
        for tween, value in zip(self.tweens, values):
            tween.to(value, animate)


class StatBars(_Animated):
    """One character's seven stats."""

    ROW = 28

    def __init__(self):
        super().__init__(len(STATS))
        self.stats, self.colour = None, None
        self.setFixedHeight(self.ROW * len(STATS))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_stats(self, stats, colour, animate=True):
        self.stats, self.colour = stats, colour
        self.move_to(stats, animate)
        self.setAccessibleName("Stats: " + ", ".join(f"{n} {v}" for n, v in zip(STATS, stats)))
        self.update()

    def paintEvent(self, _event):
        if not self.stats:
            return
        p, t = QPainter(self), theme.t
        p.setRenderHint(QPainter.Antialiasing)
        for i, name in enumerate(STATS):
            y = i * self.ROW
            p.setFont(font(BODY))
            p.setPen(QColor(t.text2))
            p.drawText(QRectF(0, y, 96, self.ROW), Qt.AlignVCenter, name)
            p.setFont(font(BODY, "Medium"))
            p.setPen(QColor(t.text))
            p.drawText(QRectF(self.width() - 40, y, 40, self.ROW), Qt.AlignVCenter | Qt.AlignRight,
                       str(self.stats[i]))
            reach, shown = self.width() - 96 - 48, self.tweens[i].value
            if i == TIER:
                draw_pips(p, 96, reach, y + 10, 8, shown, self.colour)
            else:
                draw_bar(p, 96, reach, y + 10, 8, shown, self.colour, t.surface)


class DuelChart(_Animated):
    """Two sets of stats, mirrored around the stat names.

    The longer bar keeps its universe colour and the shorter one goes grey, so colour
    answers "who takes this stat" and position answers "who is who".
    """

    def __init__(self):
        super().__init__(len(STATS) * 2)
        self.left = self.right = None
        self._hover, self._roomy = -1, 44
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._fit()

    @property
    def narrow(self):
        return self.width() < 600

    @property
    def row(self):
        return 52 if self.narrow else self._roomy

    def set_room(self, height):
        """Taller windows get more air between rows, up to a point."""
        self._roomy = min(60, max(44, height // len(STATS)))
        self._fit()

    def _fit(self):
        self.setFixedHeight(self.row * len(STATS))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def set_fighters(self, left, right, animate=True):
        self.left, self.right = left, right
        self.move_to(tuple(left.stats) + tuple(right.stats), animate)
        self.setAccessibleName(f"{left.title} against {right.title}")
        self.setAccessibleDescription("; ".join(self._sentence(i) for i in range(len(STATS))))
        self.update()

    def score(self):
        pairs = list(zip(self.left.stats, self.right.stats))
        return sum(a > b for a, b in pairs), sum(b > a for a, b in pairs)

    def _decimals(self):
        return any(v != int(v) for v in tuple(self.left.stats) + tuple(self.right.stats))

    def _sentence(self, i):
        a, b, d = self.left.stats[i], self.right.stats[i], self._decimals()
        text = f"{STATS[i]}: {self.left.title} {number(a, d)}, {self.right.title} {number(b, d)}"
        if a + b:
            share = round(100 * a / (a + b))
            text += f". That is {share}% to {100 - share}% of the total"
        if i != TIER and max(a, b) > STAT_MAX:
            text += ". Bars stop at 100"
        return text

    def _row_at(self, y):
        i = int(y // self.row)
        return i if 0 <= i < len(STATS) else -1

    def mouseMoveEvent(self, event):
        i = self._row_at(event.y())
        if i != self._hover:
            self._hover = i
            self.update()

    def leaveEvent(self, _event):
        self._hover = -1
        self.update()

    def event(self, event):
        if event.type() == QEvent.ToolTip and self.left:
            i = self._row_at(event.pos().y())
            if i >= 0:
                QToolTip.showText(event.globalPos(), self._sentence(i), self,
                                  QRectF(0, i * self.row, self.width(), self.row).toRect())
            return True
        return super().event(event)

    def paintEvent(self, _event):
        if not self.left:
            return
        p, t = QPainter(self), theme.t
        p.setRenderHint(QPainter.Antialiasing)
        decimals, mid, count = self._decimals(), self.width() / 2, len(STATS)
        for i, name in enumerate(STATS):
            y, a, b = i * self.row, self.left.stats[i], self.right.stats[i]
            if i == self._hover:
                p.fillRect(QRectF(0, y, self.width(), self.row), QColor(t.raised))
            ground = t.raised if i == self._hover else t.surface
            colours = [t.universe(f.universe) if won else QColor(t.muted_bar)
                       for f, won in ((self.left, a > b), (self.right, b > a))]
            if self.narrow:
                label = QRectF(0, y + 6, self.width(), 20)
                value_l = value_r = label.adjusted(4, 0, -4, 0)
                align_l, align_r = Qt.AlignLeft, Qt.AlignRight
                inner, outer, bar_y, bar_h = 2, 4, y + 30, 12
            else:
                label = QRectF(mid - 60, y, 120, self.row)
                value_l = QRectF(mid - 60 - 56, y, 52, self.row)
                value_r = QRectF(mid + 60 + 4, y, 52, self.row)
                align_l, align_r = Qt.AlignRight, Qt.AlignLeft
                inner, outer, bar_y, bar_h = 128, 8, y + (self.row - 16) / 2, 16
            p.setFont(font(BODY))
            p.setPen(QColor(t.text2))
            p.drawText(label, Qt.AlignCenter, name)
            for rect, align, value, won in ((value_l, align_l, a, a >= b), (value_r, align_r, b, b >= a)):
                p.setFont(font(LEAD, "Semibold" if won else "Text"))
                p.setPen(QColor(t.text if won else t.text2))
                p.drawText(rect, align | Qt.AlignVCenter, number(value, decimals))
            reach = mid - inner - outer
            for side, colour, shown in ((-1, colours[0], self.tweens[i].value),
                                        (1, colours[1], self.tweens[count + i].value)):
                if i == TIER:
                    draw_pips(p, mid + side * inner, side * reach, bar_y, bar_h, shown, colour)
                else:
                    draw_bar(p, mid + side * inner, side * reach, bar_y, bar_h, shown, colour, ground)


