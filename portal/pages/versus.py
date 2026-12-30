"""Versus: sixteen ready matchups, or any two names typed into the stage."""
from PyQt5.QtCore import QModelIndex, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (QColor, QFontMetricsF, QPainter, QPen, QStandardItem, QStandardItemModel)
from PyQt5.QtWidgets import (QButtonGroup, QCompleter, QHBoxLayout, QLineEdit, QListView, QMenu,
                             QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

from .. import catalog, data
from ..store import store
from ..theme import (BODY, DARK, INK, LEAD, LIGHT, PAPER, SLANT, SMALL, font, mix, theme)
from ..ui.controls import Button, Label, Message, Pressable, claims_escape, slanted
from ..ui.layout import Loaded, Scroll, Surface
from ..ui.stats import DuelChart

SIDE_LIST = 1080  # wide enough for the matchup list to sit beside the stage


class _Suggestion(QStyledItemDelegate):
    def sizeHint(self, _option, _index):
        return QSize(200, 48)

    def paint(self, p, option, index):
        t, rect = theme.t, QRectF(option.rect)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        hot = option.state & (QStyle.State_Selected | QStyle.State_MouseOver)
        p.fillRect(rect, QColor(t.raised if hot else t.surface))
        universe = catalog.BY_KEY.get(index.data(Qt.UserRole + 2))
        swatch(p, rect.x() + 12, rect.center().y() - 6, universe.key if universe else None)
        p.setFont(font(BODY, "Medium"))
        p.setPen(QColor(t.text))
        p.drawText(rect.adjusted(34, 6, -8, -22), Qt.AlignVCenter, index.data(Qt.UserRole))
        p.setFont(font(SMALL))
        p.setPen(QColor(t.text2))
        p.drawText(rect.adjusted(34, 24, -8, -6), Qt.AlignVCenter, index.data(Qt.UserRole + 1))
        p.restore()


def swatch(p, x, y, key):
    p.setPen(Qt.NoPen)
    p.setBrush(theme.t.universe(key))
    p.drawPath(slanted(QRectF(x, y, 12, 12), left=4, right=4))


class NameField(QLineEdit):
    """A fighter's name, set large, that is also the search box for replacing them."""

    committed = pyqtSignal(str)

    def __init__(self, side, ink, ground):
        super().__init__()
        self.side, self.ink, self.ground, self.accepted, self._size = side, ink, ground, "", 44
        self.setAccessibleName(f"{side} fighter")
        self.setPlaceholderText("Type a name")
        self.setAlignment(Qt.AlignLeft if side == "Left" else Qt.AlignRight)
        self.setToolTip("Type to choose someone else")
        self.model = QStandardItemModel(self)
        self.completer_ = QCompleter(self.model, self)
        self.completer_.setCompletionRole(Qt.UserRole)
        self.completer_.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        self.completer_.setMaxVisibleItems(7)
        popup = QListView()
        popup.setObjectName("popup")
        popup.setMouseTracking(True)
        self.completer_.setPopup(popup)
        popup.setItemDelegate(_Suggestion(popup))
        self.completer_.setWidget(self)
        self.completer_.activated[str].connect(self._take)
        self.textEdited.connect(self._suggest)
        self.returnPressed.connect(self._enter)
        self._restyle()

    def options(self, text):
        """Best matches first: names that start with the text, then names that contain it."""
        lib, want = store.library, text.casefold().strip()
        found = []
        entries = [(c.title, ", ".join(x for x in (c.subtitle, c.universe.name) if x), c.universe.key)
                   for c in lib.characters.values() if c.stats and c.universe]
        entries += [(catalog.team_label(lib.teams[i].name), "Team average", line[0])
                    for i, line in catalog.LINEUPS.items() if i in lib.teams]
        for title, note, key in entries:
            hay = f"{title} {note}".casefold()
            if want in hay:
                rank = 0 if title.casefold().startswith(want) else 1 if f" {want}" in f" {hay}" else 2
                found.append((rank, title.casefold(), title, note, key))
        return sorted(found)

    def _suggest(self, text):
        if not store.library:
            return
        self.model.clear()
        for _, _, title, note, key in (self.options(text) if text.strip() else []):
            item = QStandardItem()
            for role, value in ((Qt.UserRole, title), (Qt.UserRole + 1, note), (Qt.UserRole + 2, key),
                                (Qt.AccessibleTextRole, f"{title}, {note}")):
                item.setData(value, role)
            self.model.appendRow(item)
        if self.model.rowCount():
            rect = self.rect()
            width = min(max(300, rect.width()), 420)
            rect.setLeft(0 if self.side == "Left" else rect.width() - width)
            rect.setWidth(width)
            self.completer_.complete(rect.translated(0, 6))
            # Qt leaves out the popup's own border and padding, which would cut off the last row.
            popup = self.completer_.popup()
            rows = min(self.model.rowCount(), self.completer_.maxVisibleItems())
            popup.resize(popup.width(), rows * popup.sizeHintForRow(0) + 2 * popup.contentsMargins().top())
            # Nothing is highlighted until the arrow keys say so, even in a list that was used before.
            self.completer_.popup().setCurrentIndex(QModelIndex())
        else:
            self.completer_.popup().hide()

    def _enter(self):
        popup = self.completer_.popup()
        # With a suggestion highlighted, Enter means that suggestion, and the completer reports it.
        if not (popup.isVisible() and popup.currentIndex().isValid()):
            self._take(self.text())

    def _take(self, text):
        text = " ".join(text.split())
        self.completer_.popup().hide()
        if not text:
            self.setText(self.accepted)
        elif text != self.accepted:
            self.setText(text)  # the stage reads both fields, so the choice has to be in this one
            self.committed.emit(text)
        self.selectAll()

    def show_name(self, name):
        self.accepted = name
        self.setText(name)
        self.setCursorPosition(0)
        self._shrink()

    def event(self, event):
        if claims_escape(event) and self.text() != self.accepted:
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.text() != self.accepted:
            self.show_name(self.accepted)
        else:
            super().keyPressEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason, Qt.MouseFocusReason):
            QTimer.singleShot(0, self.selectAll)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        # Opening the suggestions or switching to another app is not a decision.
        if event.reason() not in (Qt.PopupFocusReason, Qt.ActiveWindowFocusReason):
            self._take_quietly()

    def _take_quietly(self):
        """Leaving the field with a name typed counts as choosing it."""
        text = " ".join(self.text().split())
        if text and text != self.accepted:
            self.committed.emit(text)
        else:
            self.show_name(self.accepted)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._shrink()

    def _shrink(self):
        size, text = min(48, max(26, self.height() - 12)), self.accepted or self.placeholderText()
        while size > 20 and QFontMetricsF(font(size, "Display")).horizontalAdvance(text) > self.width() - 12:
            size -= 1
        if size != self._size:
            self._size = size
            self._restyle()

    def _restyle(self):
        ink, ground = self.ink.name(), self.ground.name()
        self.setStyleSheet(
            f'QLineEdit, QLineEdit:hover, QLineEdit:focus {{ background: transparent; border: 0; padding: 0;'
            f' min-height: 0; color: {ink}; font-family: "Portal Display"; font-size: {self._size}px;'
            f' selection-background-color: {ink}; selection-color: {ground}; }}')

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        strong = self.hasFocus() or self.underMouse()
        p.setPen(QPen(mix(self.ground, self.ink, 1.0 if strong else 0.45), 2 if self.hasFocus() else 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)


class Stage(QWidget):
    """Black meets white across the slanted gutter, the way the Versus artwork does."""

    committed = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(176)
        self.fighters = (None, None)
        self.fields = (NameField("Left", PAPER, INK), NameField("Right", INK, PAPER))
        for f in self.fields:
            f.setParent(self)
            f.committed.connect(lambda _: self.committed.emit(*(x.text() for x in self.fields)))

    def set_fighters(self, left, right):
        self.fighters = (left, right)
        for field, fighter in zip(self.fields, self.fighters):
            field.show_name(fighter.title)
        self.update()

    @property
    def compact(self):
        return self.width() < 600

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w, compact = self.width(), self.compact
        self.setFixedHeight(128 if compact else 176)
        margin, gap = (16, 26) if compact else (24, 64)
        width, height = w // 2 - margin - gap, 44 if compact else 60
        top = 26 if compact else 38
        self.fields[0].setGeometry(margin, top, width, height)
        self.fields[1].setGeometry(w - margin - width, top, width, height)

    def paintEvent(self, _event):
        p, w, h = QPainter(self), self.width(), self.height()
        p.setRenderHint(QPainter.Antialiasing)
        lean = SLANT * h
        p.fillRect(self.rect(), INK)
        right = QRectF(w / 2 - lean / 2, 0, w / 2 + lean / 2, h)
        p.fillPath(slanted(right, left=lean), PAPER)
        if not self.fighters[0]:
            return
        foot = 6
        for i, fighter in enumerate(self.fighters):
            tokens = DARK if i == 0 else LIGHT
            if fighter.universe:
                strip = (QRectF(0, h - foot, w / 2 - lean / 2 + SLANT * foot, foot) if i == 0
                         else QRectF(w / 2 - lean / 2, h - foot, w / 2 + lean / 2, foot))
                shape = slanted(strip, right=SLANT * foot) if i == 0 else slanted(strip, left=SLANT * foot)
                p.fillPath(shape, tokens.universe(fighter.universe))
            field = self.fields[i].geometry()
            note_font = font(SMALL if self.compact else LEAD)
            fm = QFontMetricsF(note_font)
            universe = catalog.BY_KEY.get(fighter.universe)
            note = fighter.subtitle
            if not self.compact and fighter.known and universe:
                note = f"{note}, {universe.name}" if note else universe.name
            p.setFont(note_font)
            p.setPen(mix(INK, PAPER, 0.74) if i == 0 else mix(PAPER, INK, 0.74))
            area = QRectF(field.x(), field.bottom() + 9, field.width(), 24)
            p.drawText(area, Qt.AlignVCenter | (Qt.AlignLeft if i == 0 else Qt.AlignRight),
                       fm.elidedText(note, Qt.ElideRight, field.width()))
        size = 22 if self.compact else 34
        face = font(size, "Display")
        fm = QFontMetricsF(face)
        p.setFont(face)
        y = h / 2 + (0 if self.compact else 6)
        mid = w / 2 + lean / 2 - SLANT * y
        p.setPen(PAPER)
        p.drawText(QPointF(mid - fm.horizontalAdvance("V") - 5, y + fm.capHeight() / 2), "V")
        p.setPen(INK)
        p.drawText(QPointF(mid + 5, y + fm.capHeight() / 2), "S")


class MatchRow(Pressable):
    def __init__(self, matchup):
        super().__init__(matchup.label)
        self.matchup = matchup
        self.setCheckable(True)
        self.setFixedHeight(34)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFont(font(BODY))

    def paintEvent(self, _event):
        p, t = self.begin(), theme.t
        rect = QRectF(self.rect()).adjusted(8, 1, -8, -1)
        if self.isChecked() or self.hover.value:
            fill = QColor(t.text)
            fill.setAlphaF(0.12 if self.isChecked() else 0.06 * self.hover.value)
            p.setPen(Qt.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(rect, 4, 4)
        swatch(p, 18, self.height() / 2 - 6, self.matchup.universe)
        f = font(BODY, "Medium" if self.isChecked() else "Text")
        p.setFont(f)
        p.setPen(QColor(t.text if self.isChecked() else t.text2))
        p.drawText(QRectF(40, 0, self.width() - 56, self.height()), Qt.AlignVCenter,
                   QFontMetricsF(f).elidedText(self.text(), Qt.ElideRight, self.width() - 56))
        self.ring(p, rect, 4)


class VersusPage(QWidget):
    go = pyqtSignal(str, object)
    GROUPS = (("Same publisher", catalog.DUELS), ("Team vs team", catalog.TEAM_DUELS))

    def __init__(self):
        super().__init__()
        self.current = catalog.DUELS[0]
        self.rows, self.group = {}, QButtonGroup(self)

        side = QWidget()
        box = QVBoxLayout(side)
        box.setContentsMargins(0, 16, 0, 16)
        box.setSpacing(2)
        self.dice = [Button("Surprise me", "dices"), Button("Surprise me", "dices")]
        for b in self.dice:
            b.setToolTip("Two random characters from different universes")
            b.clicked.connect(lambda _=False, b=b: self.surprise(not b.ringed))
        self.dice[0].setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        top = QHBoxLayout()
        top.setContentsMargins(8, 0, 8, 14)
        top.addWidget(self.dice[0])
        box.addLayout(top)
        for i, (title, matchups) in enumerate(self.GROUPS):
            head = Label(title, LEAD, "Semibold")
            head.setContentsMargins(18, 20 if i else 0, 0, 6)
            box.addWidget(head)
            for m in matchups:
                row = MatchRow(m)
                row.clicked.connect(lambda _=False, m=m: self.show_matchup(m, not self.rows[m.key].ringed))
                self.rows[m.key] = row
                self.group.addButton(row)
                box.addWidget(row)
        box.addStretch(1)
        self.side = Surface("right")
        self.side.setFixedWidth(296)
        lay = QVBoxLayout(self.side)
        lay.setContentsMargins(0, 0, 1, 0)
        lay.addWidget(Scroll(side))

        self.stage, self.chart = Stage(), DuelChart()
        self.stage.committed.connect(self.show_names)
        self.menu_button = Button("Choose a matchup", "chevron-down", "secondary")
        self.menu_button.clicked.connect(self._menu)
        self.verdict = Label("", LEAD, "Medium", wrap=True)
        self.note = Label("", BODY, tone="text2", wrap=True)
        self.lines = (Label("", BODY, tone="text2", wrap=True), Label("", BODY, tone="text2", wrap=True))
        self.lines[1].setAlignment(Qt.AlignRight | Qt.AlignTop)

        self.report = QWidget()
        rep = self.report_box = QVBoxLayout(self.report)
        rep.setSpacing(0)
        rep.addWidget(self.verdict)
        rep.addWidget(self.note)
        rep.addSpacing(16)
        rep.addWidget(self.chart)
        rep.addSpacing(16)
        teams = QHBoxLayout()
        teams.setSpacing(32)
        teams.addWidget(self.lines[0], 1, Qt.AlignTop)
        teams.addWidget(self.lines[1], 1, Qt.AlignTop)
        rep.addLayout(teams)
        rep.addStretch(1)
        self.empty = Message()
        self.empty.hide()

        self.picker = Surface("bottom")
        self.pick = pick = QHBoxLayout(self.picker)
        pick.addWidget(self.menu_button)
        pick.addStretch(1)
        pick.addWidget(self.dice[1])

        arena = Surface()
        col = QVBoxLayout(arena)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(self.picker)
        col.addWidget(self.stage)
        col.addWidget(self.empty, 1)
        self.scroll = Scroll(self.report)
        col.addWidget(self.scroll, 1)

        body = Surface()
        across = QHBoxLayout(body)
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        across.addWidget(self.side)
        across.addWidget(arena, 1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(Loaded(body))
        store.changed.connect(self.refresh)
        self.refresh()

    # ---- choosing
    def refresh(self):
        if not store.library:
            return
        if isinstance(self.current, catalog.Matchup):
            self.show_matchup(self.current, False)
        else:
            self.show_names(*self.current, animate=False)

    def open(self, target):
        if isinstance(target, catalog.Matchup):
            self.show_matchup(target)
        elif target:
            left, right = target
            if right is None:
                # Keep whoever is already on the right unless that would be the same person.
                right = self.stage.fields[1].accepted
                if right == left:
                    right = self.stage.fields[0].accepted
            self.show_names(left, right)
            if target[1] is None:
                self.stage.fields[1].setFocus(Qt.ShortcutFocusReason)

    def show_matchup(self, matchup, animate=True):
        self.current = matchup
        if store.library:
            try:
                left, right = store.library.matchup(matchup)
            except KeyError:
                left = right = None
            self.rows[matchup.key].setChecked(True)
            if not left or not left.stats or not right.stats:
                return self._nothing("This matchup is missing its data",
                                     "One of its characters or their stats is no longer in the database.")
            self._show(left, right, animate)

    def surprise(self, animate=True):
        pair = store.library and store.library.surprise([f.accepted for f in self.stage.fields])
        if pair:
            self.show_names(pair[0].title, pair[1].title, animate)

    def show_names(self, left, right, animate=True):
        self.current = (left, right)
        self._uncheck()
        a, b = store.library.find(left), store.library.find(right)
        a, b = (x if x and x.stats else None for x in (a, b))
        if not a and not b:
            for field, name in zip(self.stage.fields, (left, right)):
                field.show_name(name)
            return self._nothing("Neither name is in the portal",
                                 f"\"{left}\" and \"{right}\" have no stats to compare. Pick a name from the list as you type.")
        a = a or data.inverse_of(left, b)
        b = b or data.inverse_of(right, a)
        for m in catalog.MATCHUPS.values():
            x, y = store.library.matchup(m) if self._complete(m) else (None, None)
            if (x, y) == (a, b):
                self.rows[m.key].setChecked(True)
        self._show(a, b, animate)

    def _complete(self, m):
        lib = store.library
        if m.is_team:
            return m.left_team in lib.teams and m.right_team in lib.teams
        return m.left[0] in lib.characters and m.right[0] in lib.characters

    def _uncheck(self):
        self.group.setExclusive(False)
        for row in self.rows.values():
            row.setChecked(False)
        self.group.setExclusive(True)

    def _nothing(self, title, body):
        self.scroll.hide()
        self.empty.show()
        self.empty.show_message(title, body)

    def _show(self, left, right, animate):
        self.empty.hide()
        self.scroll.show()
        self.stage.set_fighters(left, right)
        self.chart.set_fighters(left, right, animate)
        a, b = self.chart.score()
        total = len(catalog.STATS)
        if a == b:
            self.verdict.setText(f"Even. {left.title} and {right.title} lead in {a} each")
        else:
            lead, n = (left, a) if a > b else (right, b)
            self.verdict.setText(f"{lead.title} ahead in {n} of {total} stats")
        notes = [f"{f.title} isn't in the portal, so these are {o.title}'s stats turned upside down."
                 for f, o in ((left, right), (right, left)) if not f.known]
        if max(left.stats[:-1] + right.stats[:-1]) > catalog.STAT_MAX:
            notes.append("Some stats run past 100. Their bars stop at the break mark.")
        self.note.setText(" ".join(notes))
        self.note.setVisible(bool(notes))
        for line, f in zip(self.lines, (left, right)):
            line.setText(", ".join(f.members))
            line.setVisible(bool(left.members or right.members))

    def _menu(self):
        menu = QMenu(self)
        for title, matchups in self.GROUPS:
            menu.addAction(title).setEnabled(False)
            for m in matchups:
                action = menu.addAction(m.label)
                action.triggered.connect(lambda _=False, m=m: self.show_matchup(m))
        menu.setMinimumWidth(280)
        menu.exec_(self.menu_button.mapToGlobal(self.menu_button.rect().bottomLeft() + QPointF(0, 4).toPoint()))

    def focus_first(self):
        self.stage.fields[0].setFocus(Qt.OtherFocusReason)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.width()
        beside = w >= SIDE_LIST
        self.side.setVisible(beside)
        self.picker.setVisible(not beside)
        room = w - (296 if beside else 0)
        margin = 16 if room < 720 else 24
        self.pick.setContentsMargins(margin, 10, margin, 10)
        # Past this the bars get too long to compare, so the report stops growing and centres.
        extra = max(0, (room - 1240) // 2)
        self.report_box.setContentsMargins(margin + extra, 20, margin + extra, 24)
        self.chart.set_room(self.height() - 176 - 180)
