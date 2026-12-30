"""Admin: sign in, then add protagonists, antagonists, teams and stats."""
from PyQt5.QtCore import QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIntValidator, QPainter
from PyQt5.QtWidgets import (QGridLayout, QHBoxLayout, QLineEdit, QSizePolicy, QStackedLayout,
                             QVBoxLayout, QWidget)

from .. import catalog, data
from ..art import Crop, library
from ..store import Task, store
from ..theme import BODY, TITLE
from ..ui.controls import Button, Field, Label, Segmented, Select
from ..ui.layout import Loaded, Scroll, Surface
from ..ui.panels import Masthead


class Picture(QWidget):
    def __init__(self, art, focus):
        super().__init__()
        self.crop = Crop(art, focus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        library.ready.connect(lambda name, _: name == art and self.update())

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#1B1C20"))
        self.crop.draw(p, QRectF(self.rect()))


class SignIn(Surface):
    passed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.picture = Picture("ysFxGz.jpg", (0.5, 0.40))
        self.box.addWidget(self.picture, 1)
        self.name, self.password = QLineEdit(), QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.fields = (Field("Admin ID", self.name), Field("Password", self.password))
        self.button = Button("Sign in", kind="primary")
        self.button.clicked.connect(self.submit)
        self.action = QWidget()
        holder = QVBoxLayout(self.action)
        holder.addWidget(self.button)
        self.name.returnPressed.connect(self.submit)
        self.password.returnPressed.connect(self.submit)
        self.error = Label("", BODY, tone="danger", wrap=True)
        self.error.hide()
        strip = QWidget()
        self.strip = outer = QVBoxLayout(strip)
        outer.setSpacing(12)
        self.grid = QGridLayout()
        self.grid.setSpacing(16)
        outer.addLayout(self.grid)
        outer.addWidget(self.error)
        self.box.addWidget(strip, 0, Qt.AlignTop)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        tall = self.width() < 720
        margin = 16 if tall else 24
        # The picture has a line written across it: cropping top and bottom is fine, the sides is not.
        self.picture.setMaximumHeight(round(self.width() * 9 / 16))
        self.strip.setContentsMargins(margin, 20, margin, 20)
        # Beside the fields, the button drops by a caption's height to share their line.
        caption = self.name.mapTo(self.fields[0], self.name.rect().topLeft()).y()
        self.action.layout().setContentsMargins(0, 0 if tall else max(caption, 22), 0, 0)
        for w in (*self.fields, self.action):
            self.grid.removeWidget(w)
        for i in range(4):
            self.grid.setColumnStretch(i, 0)
        for i, f in enumerate(self.fields):
            f.setMaximumWidth(16777215 if tall else 320)
            self.grid.addWidget(f, i if tall else 0, 0 if tall else i, Qt.AlignTop)
        self.grid.setColumnStretch(0, 1)
        if tall:
            self.grid.addWidget(self.action, 2, 0, Qt.AlignLeft)
        else:
            self.grid.setColumnStretch(1, 1)
            self.grid.addWidget(self.action, 0, 2, Qt.AlignTop)
            self.grid.setColumnStretch(3, 1)

    def submit(self):
        missing = False
        for field, message in zip(self.fields, ("Enter your admin ID", "Enter your password")):
            if not field.control.text():
                field.set_error(message)
                if not missing:
                    field.control.setFocus()
                missing = True
        if missing:
            return
        self.error.hide()
        self._busy(True)
        who, password = self.name.text(), self.password.text()
        Task(lambda: data.check_admin(who, password), lambda ok: self._answer(ok, who), self._failed)

    def _busy(self, busy):
        self.button.setEnabled(not busy)
        self.button.setText("Signing in" if busy else "Sign in")
        self.button.updateGeometry()

    def _answer(self, ok, who):
        self._busy(False)
        if ok:
            self.password.clear()
            self.passed.emit(who)
        else:
            self._say("That ID and password don't match an admin.")
            self.password.setFocus()
            self.password.selectAll()

    def _failed(self, error):
        self._busy(False)
        if error.code == 1146:
            self._say("This database has no admin account yet. Run: python setup_database.py")
        else:
            self._say(f"{error.title}. {error.detail}")

    def _say(self, text):
        self.error.setText(text)
        self.error.show()


class Form(QWidget):
    """A titled group of fields with its own submit button and its own errors."""

    added = pyqtSignal(str)

    def __init__(self, title, button):
        super().__init__()
        self.fields = {}
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(16)
        box.addWidget(Label(title, TITLE, "Semibold"))
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(16)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        box.addLayout(self.grid)
        self.error = Label("", BODY, tone="danger", wrap=True)
        self.error.hide()
        box.addWidget(self.error)
        self.button = Button(button, kind="primary")
        self.button.clicked.connect(self.submit)
        box.addWidget(self.button, 0, Qt.AlignLeft)
        box.addStretch(1)

    def text(self, key, label, limit=30, hint="", span=1):
        edit = QLineEdit()
        edit.setMaxLength(limit)
        return self._place(key, Field(label, edit, hint), span)

    def number(self, key, label, low, high, hint="", span=1):
        edit = QLineEdit()
        edit.setValidator(QIntValidator(0, 999999, edit))
        edit.setProperty("range", (low, high))
        return self._place(key, Field(label, edit, hint), span)

    def choice(self, key, label, span=1):
        return self._place(key, Field(label, Select()), span)

    def _place(self, key, field, span):
        self.fields[key] = field
        n = sum(f.property("span") or 1 for f in self.fields.values() if f is not field)
        if span == 2 and n % 2:
            n += 1
        field.setProperty("span", span)
        self.grid.addWidget(field, n // 2, n % 2, 1, span, Qt.AlignTop)
        if isinstance(field.control, QLineEdit):
            field.control.returnPressed.connect(self.submit)
        return field.control

    def values(self):
        """The field values, or None with every problem marked and the first one focused."""
        out, first = {}, None
        for key, field in self.fields.items():
            control, problem = field.control, ""
            if isinstance(control, Select):
                out[key] = control.currentData()
                problem = "" if out[key] is not None else "Choose one"
            else:
                raw, limits = control.text().strip(), control.property("range")
                if not raw:
                    problem = "Required"
                elif limits:
                    out[key] = int(raw)
                    if not limits[0] <= out[key] <= limits[1]:
                        problem = f"Between {limits[0]} and {limits[1]}"
                else:
                    out[key] = raw
            field.set_error(problem)
            if problem and first is None:
                first = control
        if first is not None:
            first.setFocus(Qt.OtherFocusReason)
            return None
        return out

    def submit(self):
        values = self.values()
        self.error.hide()
        if values is None or not self.button.isEnabled():
            return
        self.button.setEnabled(False)
        Task(lambda: self.save(values), lambda _: self._saved(values), self._failed)

    def _saved(self, values):
        self.button.setEnabled(True)
        for field in self.fields.values():
            if isinstance(field.control, QLineEdit):
                field.control.clear()
        self.added.emit(self.receipt(values))
        store.load()

    def _failed(self, error):
        self.button.setEnabled(True)
        if error.code == 1062 and "id" in self.fields:
            self.fields["id"].set_error("Already taken")
            self.fields["id"].control.setFocus()
            self.fields["id"].control.selectAll()
        else:
            self.error.setText(f"{error.title}. {error.detail}")
            self.error.show()

    @staticmethod
    def fill(select, options, keep=None):
        """Swap a select's options without losing the current choice."""
        keep = select.currentData() if keep is None else keep
        select.blockSignals(True)
        select.clear()
        for value, label in options:
            select.addItem(label, value)
        select.setCurrentIndex(select.findData(keep) if keep is not None else -1)
        select.blockSignals(False)
        select.update()

    # Subclasses provide these.
    def save(self, values):
        raise NotImplementedError

    def receipt(self, values):
        raise NotImplementedError

    def refresh(self):
        raise NotImplementedError


def _publishers():
    return [(pid, catalog.BY_PUBLISHER[pid].name if pid in catalog.BY_PUBLISHER else name.title())
            for pid, name in store.library.publishers]


def _teams():
    return sorted(((t.id, catalog.team_label(t.name)) for t in store.library.teams.values()), key=lambda x: x[1])


class CharacterForm(Form):
    def __init__(self, role):
        super().__init__(f"New {role.lower()}", f"Add {role.lower()}")
        self.role = role
        self.id = self.number("id", f"{role} ID", 1, 999999)
        self.year = self.number("year", "First appearance", 1800, 2100)
        self.name = self.text("name", "Name")
        self.alias = self.text("alias", "Alias")
        self.publisher = self.choice("publisher", "Publisher")
        self.team = self.choice("team", "Team")
        if role == "Protagonist":
            self.creator = self.text("creator", "Creator", 25, span=2)
        else:
            self.rival = self.choice("rival", "Up against", span=2)

    def refresh(self):
        lib = store.library
        self.fill(self.publisher, _publishers())
        self.fill(self.team, _teams())
        if self.role == "Antagonist":
            heroes = sorted(((c.id, c.title) for c in lib.characters.values() if c.role == "Protagonist"),
                            key=lambda x: x[1].casefold())
            # The placeholder row stands for "nobody", as it always has.
            self.fill(self.rival, [(catalog.PLACEHOLDER_PROTAGONIST, "Nobody in particular")] + heroes)
        if not self.id.text():
            self.id.setText(str(lib.next_ids[self.role.lower()]))

    def save(self, v):
        if self.role == "Protagonist":
            return data.add_protagonist(v["id"], v["publisher"], v["team"], v["name"], v["alias"],
                                        v["year"], v["creator"])
        return data.add_antagonist(v["id"], v["publisher"], v["team"], v["rival"], v["name"],
                                   v["alias"], v["year"])

    def receipt(self, v):
        return f"Added {v['alias']}. Now give them stats"


class StatsForm(Form):
    def __init__(self, role):
        super().__init__("Stats", "Add stats")
        self.role, self.wanted = role, None
        self.who = self.choice("who", role, span=2)
        for stat in catalog.STATS[:-1]:
            self.number(stat, stat, 0, 999)
        self.number("Tier", "Tier", 1, catalog.TIER_MAX, hint=f"1 to {catalog.TIER_MAX}")
        self.fields["Intelligence"]._hint = "0 to 100. Use 999 for off the scale"
        self.fields["Intelligence"].set_error("")
        self.full = Label(f"Every {role.lower()} already has stats.", BODY, tone="text2", wrap=True)
        self.layout().insertWidget(1, self.full)

    def refresh(self):
        waiting = [(c.id, f"{c.title} ({c.id})") for c in store.library.characters.values()
                   if c.role == self.role and not c.stats]
        self.fill(self.who, waiting, self.wanted or (waiting[0][0] if len(waiting) == 1 else None))
        self.wanted = None
        self.full.setVisible(not waiting)
        for field in self.fields.values():
            field.setEnabled(bool(waiting))
        self.button.setEnabled(bool(waiting))

    def save(self, v):
        self.name = self.who.currentText()
        return data.add_stats(v["who"], self.role, [v[s] for s in catalog.STATS])

    def receipt(self, v):
        c = store.library.characters.get(v["who"])
        return f"Added stats for {c.title if c else v['who']}"


class TeamForm(Form):
    def __init__(self):
        super().__init__("New team", "Add team")
        self.id = self.number("id", "Team ID", 1, 999999)
        self.number("size", "Number of characters", 0, 999)
        self.text("name", "Name", 25)
        self.text("founder", "Created by", 30)

    def refresh(self):
        if not self.id.text():
            self.id.setText(str(store.library.next_ids["team"]))

    def save(self, v):
        return data.add_team(v["id"], v["name"], v["founder"], v["size"])

    def receipt(self, v):
        return f"Added {catalog.team_label(v['name'])}"


class Desk(QWidget):
    """The signed-in side: one tab per kind of record."""

    left = pyqtSignal()
    added = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.tabs = Segmented((("Protagonist", "Protagonist"), ("Antagonist", "Antagonist"), ("Team", "Team")),
                              "What to add")
        self.tabs.changed.connect(self.show_tab)
        out = Button("Sign out", "log-out", "ghost")
        out.clicked.connect(self.left)
        bar = Surface("bottom")
        self.bar = row = QHBoxLayout(bar)
        row.addWidget(self.tabs)
        row.addStretch(1)
        row.addWidget(out)

        self.pages, self.forms = {}, []
        self.stack = QStackedLayout()
        for role in ("Protagonist", "Antagonist"):
            self._page(role, [CharacterForm(role), StatsForm(role)])
        self._page("Team", [TeamForm()])

        self.masthead = Masthead("Admin", "batman12.jpg", (0.5, 0.52), share=0.42)
        self.masthead.set_note("Add characters, stats and teams")
        content = Surface()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(bar)
        lay.addLayout(self.stack, 1)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.masthead)
        box.addWidget(Loaded(content), 1)
        store.changed.connect(self.refresh)
        self.refresh()

    def _page(self, key, forms):
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setHorizontalSpacing(56)
        grid.setVerticalSpacing(40)
        for form in forms:
            form.setMaximumWidth(520)
            form.added.connect(self.added)
        self.forms += forms
        self.pages[key] = (Scroll(inner), grid, forms)
        self.stack.addWidget(self.pages[key][0])

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.width()
        self.masthead.setFixedHeight(96 if w < 720 or self.height() < 700 else 152)
        margin = 16 if w < 720 else 24
        # Same as the roster's toolbar: the first tab's label sits on the page's text edge.
        self.bar.setContentsMargins(16 if w < 720 else 9, 12, 16, 12)
        for _, grid, forms in self.pages.values():
            grid.setContentsMargins(margin, 24, margin, 24)
            for f in forms:
                grid.removeWidget(f)
            side_by_side = w >= 900
            for i, f in enumerate(forms):
                grid.addWidget(f, 0 if side_by_side else i, i if side_by_side else 0, Qt.AlignTop)
            for c in range(3):
                grid.setColumnStretch(c, 0)
            for c in range(len(forms) if side_by_side else 1):
                grid.setColumnStretch(c, 1)
            if side_by_side:
                grid.setColumnStretch(2, max(0, 1 if w > 1200 else 0))
            grid.setRowStretch(3, 1)

    def show_tab(self, key):
        self.tabs.select(key)
        self.stack.setCurrentWidget(self.pages[key][0])

    def refresh(self):
        # While a reload is running the library is still the old one, and so are its next free IDs.
        if store.library and not store.loading:
            for form in self.forms:
                form.refresh()


class AdminPage(QWidget):
    said = pyqtSignal(str)
    go = pyqtSignal(str, object)

    def __init__(self):
        super().__init__()
        self.sign_in, self.desk = SignIn(), None
        self.stack = QStackedLayout(self)
        self.stack.addWidget(self.sign_in)
        self.sign_in.passed.connect(self._enter)
        self._tab = "Protagonist"

    def _enter(self, _who):
        if self.desk is None:
            self.desk = Desk()
            self.desk.added.connect(self.said)
            self.desk.left.connect(self._leave)
            self.stack.addWidget(self.desk)
        self.desk.show_tab(self._tab)
        self.stack.setCurrentWidget(self.desk)

    def _leave(self):
        self.stack.setCurrentWidget(self.sign_in)
        self.sign_in.name.setFocus()

    def open(self, tab):
        self._tab = tab or self._tab
        if self.desk:
            self.desk.show_tab(self._tab)

    def focus_first(self):
        if self.stack.currentWidget() is self.sign_in:
            self.sign_in.name.setFocus(Qt.OtherFocusReason)


