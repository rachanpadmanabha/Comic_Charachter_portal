"""The record table: sortable columns when there is room, two-line rows when there isn't."""
from dataclasses import dataclass
from typing import Callable

from PyQt5.QtCore import QAbstractTableModel, QModelIndex, QPointF, QRectF, QSortFilterProxyModel, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PyQt5.QtWidgets import QAbstractItemView, QHeaderView, QStyle, QStyledItemDelegate, QTableView

from ..theme import BODY, SMALL, draw_icon, font, mix, theme

ROW, TALL_ROW, PAD, EDGE = 40, 60, 16, 24


@dataclass(frozen=True)
class Column:
    title: str
    text: Callable  # record -> str
    weight: float  # share of the width
    keep: int = 0  # dropped when the table is narrower than this many pixels
    lead: bool = False
    numeric: bool = False
    sort: Callable = None  # record -> sort key, when the text would sort wrongly


class _Model(QAbstractTableModel):
    def __init__(self, columns):
        super().__init__()
        self.columns, self.records = columns, []

    def set_records(self, records):
        self.beginResetModel()
        self.records = list(records)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.records)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def data(self, index, role=Qt.DisplayRole):
        column, record = self.columns[index.column()], self.records[index.row()]
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            return column.text(record)
        if role == Qt.UserRole:
            return record
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.columns[section].title
        return None


class _Proxy(QSortFilterProxyModel):
    def __init__(self, model, haystack):
        super().__init__()
        self.setSourceModel(model)
        self.haystack, self.words, self.keep = haystack, [], lambda record: True

    def filterAcceptsRow(self, row, _parent):
        record = self.sourceModel().records[row]
        text = self.haystack(record).casefold()
        return self.keep(record) and all(w in text for w in self.words)

    def lessThan(self, a, b):
        column = self.sourceModel().columns[a.column()]
        key = column.sort or (lambda r: column.text(r).casefold())
        x, y = key(a.data(Qt.UserRole)), key(b.data(Qt.UserRole))
        return x < y


class _Header(QHeaderView):
    def __init__(self, table):
        super().__init__(Qt.Horizontal, table)
        self.setSectionsClickable(True)
        self.setFixedHeight(36)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setHighlightSections(False)

    def paintSection(self, painter, rect, index):
        t, column = theme.t, self.model().sourceModel().columns[index]
        sorted_here = self.sortIndicatorSection() == index and self.parent().model().sortColumn() >= 0
        hot = rect.contains(self.viewport().mapFromGlobal(self.cursor().pos()))
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(rect, QColor(t.surface))
        painter.setPen(QColor(t.line))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        f = font(SMALL, "Medium")
        painter.setFont(f)
        painter.setPen(QColor(t.text if sorted_here or hot else t.text3))
        area = QRectF(rect).adjusted(EDGE if index == 0 else PAD, 0, -PAD, 0)
        width = QFontMetricsF(f).horizontalAdvance(column.title)
        x = area.right() - width if column.numeric else area.left()
        painter.drawText(QRectF(x, area.top(), width + 4, area.height()), Qt.AlignVCenter, column.title)
        if sorted_here:
            up = self.sortIndicatorOrder() == Qt.AscendingOrder
            at = x - 18 if column.numeric else x + width + 4
            draw_icon(painter, "arrow-up" if up else "arrow-down",
                      QRectF(at, rect.center().y() - 6.5, 14, 14), t.text)
        painter.restore()


class _Delegate(QStyledItemDelegate):
    def paint(self, p, option, index):
        table, t, record = self.parent(), theme.t, index.data(Qt.UserRole)
        column, rect = table.columns[index.column()], QRectF(option.rect)
        chosen = bool(option.state & QStyle.State_Selected)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if chosen:
            p.fillRect(rect, mix(t.surface, table.accent, 0.24 if t.name == "dark" else 0.14))
        elif index.row() == table.hovered:
            p.fillRect(rect, QColor(t.raised))
        if not chosen:
            p.setPen(QColor(t.line))
            p.drawLine(rect.bottomLeft(), rect.bottomRight())
        if table.stacked:
            self._stacked(p, rect, table, record)
        else:
            text = column.text(record)
            f = font(BODY, "Medium" if column.lead else "Text")
            area = rect.adjusted(EDGE if index.column() == 0 else PAD, 0, -PAD, 0)
            p.setFont(f)
            p.setPen(QColor(t.text if column.lead or chosen else t.text2))
            align = Qt.AlignRight if column.numeric else Qt.AlignLeft
            p.drawText(area, align | Qt.AlignVCenter,
                       QFontMetricsF(f).elidedText(text, Qt.ElideRight, area.width()))
        if chosen and table.ringed:
            first = index.column() == table.first_visible()
            last = index.column() == table.last_visible()
            p.setPen(QPen(QColor(t.text), 2))
            box = rect.adjusted(1, 1, -1, -1)
            p.drawLine(QRectF(rect).topLeft() + QPointF(0, 1), QRectF(rect).topRight() + QPointF(0, 1))
            p.drawLine(QRectF(rect).bottomLeft() - QPointF(0, 1), QRectF(rect).bottomRight() - QPointF(0, 1))
            if first:
                p.drawLine(box.topLeft(), box.bottomLeft())
            if last:
                p.drawLine(box.topRight(), box.bottomRight())
        p.restore()

    def _stacked(self, p, rect, table, record):
        t, (title, body, aside) = theme.t, table.summary(record)
        area = rect.adjusted(PAD, 0, -PAD, 0)
        small, strong = font(SMALL), font(BODY + 1, "Medium")
        aside_w = QFontMetricsF(small).horizontalAdvance(aside)
        p.setPen(QColor(t.text2))
        p.setFont(small)
        p.drawText(area, Qt.AlignRight | Qt.AlignVCenter, aside)
        room = area.width() - aside_w - 12
        p.drawText(QRectF(area.x(), rect.y() + 31, room, 20), Qt.AlignVCenter,
                   QFontMetricsF(small).elidedText(body, Qt.ElideRight, room))
        p.setPen(QColor(t.text))
        p.setFont(strong)
        p.drawText(QRectF(area.x(), rect.y() + 9, room, 22), Qt.AlignVCenter,
                   QFontMetricsF(strong).elidedText(title, Qt.ElideRight, room))


class RecordTable(QTableView):
    picked = pyqtSignal(object)  # selection moved
    opened = pyqtSignal(object)  # clicked or Enter, for layouts where details replace the list

    def __init__(self, columns, summary, haystack, name):
        super().__init__()
        self.columns, self.summary = columns, summary
        self.accent, self.hovered, self.ringed, self.stacked = QColor("#888888"), -1, False, False
        self.source = _Model(columns)
        self.proxy = _Proxy(self.source, haystack)
        self.setModel(self.proxy)
        self.setAccessibleName(name)
        self.setItemDelegate(_Delegate(self))
        self.setHorizontalHeader(_Header(self))
        self.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
        self.setSortingEnabled(True)
        self.proxy.sort(-1)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(ROW)
        self.verticalHeader().setMinimumSectionSize(ROW)
        self.setShowGrid(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTabKeyNavigation(False)
        self.setMouseTracking(True)
        self.entered.connect(self._hover)
        self.clicked.connect(lambda i: self.opened.emit(i.data(Qt.UserRole)))
        self.selectionModel().currentRowChanged.connect(self._moved)
        theme.changed.connect(lambda: (self.viewport().update(), self.horizontalHeader().viewport().update()))

    # ---- data

    def set_records(self, records):
        self.source.set_records(records)

    def set_filter(self, text, keep):
        self.proxy.words, self.proxy.keep = text.casefold().split(), keep
        self.proxy.invalidateFilter()

    def visible(self):
        return self.proxy.rowCount()

    def current(self):
        index = self.currentIndex()
        return index.data(Qt.UserRole) if index.isValid() else None

    def select(self, record_id=None):
        """Select a record by id, or the first row."""
        for row in range(self.proxy.rowCount()):
            index = self.proxy.index(row, 0)
            if record_id is None or index.data(Qt.UserRole).id == record_id:
                self.setCurrentIndex(index)
                self.scrollTo(index)
                return True
        return False

    # ---- layout

    def set_stacked(self, stacked):
        self.stacked = stacked
        self.horizontalHeader().setVisible(not stacked)
        self.verticalHeader().setDefaultSectionSize(TALL_ROW if stacked else ROW)
        self._fit()

    def _fit(self):
        width = self.viewport().width()
        if self.stacked:
            shown = [0]
        else:
            shown = [i for i, c in enumerate(self.columns) if width >= c.keep]
        total, used = sum(self.columns[i].weight for i in shown), 0
        for i, column in enumerate(self.columns):
            self.setColumnHidden(i, i not in shown)
            if i in shown:
                size = width - used if i == shown[-1] else round(width * column.weight / total)
                self.setColumnWidth(i, size)
                used += size

    def first_visible(self):
        return next(i for i in range(len(self.columns)) if not self.isColumnHidden(i))

    def last_visible(self):
        return next(i for i in reversed(range(len(self.columns))) if not self.isColumnHidden(i))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    # ---- interaction

    def _hover(self, index):
        self.hovered = index.row()
        self.viewport().update()

    def leaveEvent(self, event):
        self.hovered = -1
        self.viewport().update()
        super().leaveEvent(event)

    def _moved(self, index, _previous):
        if index.isValid():
            self.picked.emit(index.data(Qt.UserRole))
        self.viewport().update()

    def focusInEvent(self, event):
        self.ringed = event.reason() != Qt.MouseFocusReason
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.ringed = False
        super().focusOutEvent(event)

    def mousePressEvent(self, event):
        self.ringed = False
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        self.ringed = True
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and self.current():
            self.opened.emit(self.current())
        else:
            super().keyPressEvent(event)
