"""Browsing: one page per universe, and the teams. Both are a list beside its details."""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QGridLayout, QHBoxLayout, QStackedLayout, QVBoxLayout, QWidget

from .. import catalog
from ..store import store
from ..theme import BODY, DISPLAY, LEAD, SMALL, theme
from ..ui.controls import Button, Label, Link, Message, SearchField, Segmented
from ..ui.layout import SPLIT, WIDEST, Loaded, Scroll, Surface, clear
from ..ui.panels import Masthead
from ..ui.stats import StatBars
from ..ui.table import Column, RecordTable
from .home import TEAMS_ART


class Facts(QWidget):
    """A short definition list. Values are text or links."""

    def __init__(self):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(0)
        self.grid.setColumnMinimumWidth(0, 96)
        self.grid.setColumnStretch(1, 1)

    def show_rows(self, rows):
        clear(self.grid)
        line = 0
        for name, values in rows:
            if not values:
                continue
            caption = Label(name, BODY, tone="text2")
            caption.setFixedHeight(28)
            self.grid.addWidget(caption, line, 0, Qt.AlignTop)
            for value in values if isinstance(values, list) else [values]:
                if isinstance(value, str):
                    value = Label(value, wrap=True)
                    value.setMinimumHeight(28)
                self.grid.addWidget(value, line, 1, Qt.AlignLeft | Qt.AlignVCenter)
                line += 1


class Detail(Surface):
    """The right-hand pane: title, facts, then whatever the subclass adds."""

    go = pyqtSignal(str, object)
    back = pyqtSignal()

    def __init__(self):
        super().__init__("left")
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setSpacing(0)
        self.back_button = Button("Back to list", "chevron-left", "ghost")
        self.back_button.clicked.connect(self.back)
        self.title = Label("", DISPLAY, "Display", wrap=True)
        self.subtitle = Label("", LEAD, tone="text2", wrap=True)
        self.facts = Facts()
        self.box.addWidget(self.title)
        self.box.addWidget(self.subtitle)
        self.box.addSpacing(16)
        self.box.addWidget(self.facts)
        self.box.addSpacing(20)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 0, 0, 0)
        outer.setSpacing(0)
        # Above the scroll area, so the way back never scrolls out of reach.
        self.back_row = QHBoxLayout()
        self.back_row.addWidget(self.back_button, 0, Qt.AlignLeft)
        outer.addLayout(self.back_row)
        self.scroll = Scroll(inner)
        outer.addWidget(self.scroll, 1)
        self.fit(False, False)

    def fit(self, alone, compact):
        """`alone`: the pane has replaced the list, so it needs a way back."""
        margin = 16 if compact else 24
        self.back_button.setVisible(alone)
        # Pulled left so the chevron, not the button's padding, sits on the page's text edge.
        self.back_row.setContentsMargins(max(0, margin - 18), 8, margin, 0)
        self.box.setContentsMargins(margin, 8 if alone else 24, margin, 24)

    def head(self, title, subtitle):
        self.title.setText(title)
        self.subtitle.setText(subtitle)
        self.subtitle.setVisible(bool(subtitle))
        self.scroll.verticalScrollBar().setValue(0)


class CharacterDetail(Detail):
    def __init__(self):
        super().__init__()
        self.bars = StatBars()
        self.missing = Label("No stats recorded for this character yet.", tone="text2", wrap=True)
        self.compare = Button("Compare", kind="primary")
        self.compare.clicked.connect(self._compare)
        self.box.addWidget(self.bars)
        self.box.addWidget(self.missing)
        self.box.addSpacing(20)
        self.box.addWidget(self.compare, 0, Qt.AlignLeft)
        self.box.addStretch(1)
        self.record = self.rival = None

    def show_record(self, c, animate=True):
        lib = store.library
        self.record = c
        self.head(c.title, c.subtitle)
        team, rivals = lib.team_of(c), lib.rivals(c)
        links = []
        for r in rivals:
            link = Link(r.title)
            link.clicked.connect(lambda _=False, r=r: self.go.emit(r.universe.key, r.id))
            links.append(link)
        team_link = None
        if team:
            team_link = Link(catalog.team_label(team.name))
            team_link.clicked.connect(lambda: self.go.emit("teams", team.id))
        self.facts.show_rows([
            ("Role", c.role),
            ("Team", [team_link] if team_link else None),
            ("First seen", str(c.year) if c.year else None),
            ("Creator", c.creator),
            ("Up against", links),
        ])
        self.bars.setVisible(bool(c.stats))
        self.missing.setVisible(not c.stats)
        if c.stats:
            self.bars.set_stats(c.stats, theme.t.universe(c.universe.key), animate)
        self.rival = next((r for r in rivals if r.stats), None)
        text = f"Compare with {self.rival.title}" if self.rival else "Compare in Versus"
        self.compare.setText(text)
        self.compare.setAccessibleName(text)
        self.compare.setVisible(bool(c.stats))
        self.compare.updateGeometry()

    def _compare(self):
        self.go.emit("versus", (self.record.title, self.rival.title if self.rival else None))

    def recolour(self):
        if self.record and self.record.stats:
            self.bars.set_stats(self.record.stats, theme.t.universe(self.record.universe.key), False)


class TeamDetail(Detail):
    def __init__(self):
        super().__init__()
        self.members_title = Label("Members", LEAD, "Semibold")
        self.members = QVBoxLayout()
        self.members.setSpacing(0)
        self.none = Label("No characters are filed under this team yet.", tone="text2", wrap=True)
        self.compare = Button("Compare", kind="primary")
        self.compare.clicked.connect(lambda: self.go.emit("versus", self.record.matchup))
        self.box.addWidget(self.compare, 0, Qt.AlignLeft)
        self.box.addSpacing(24)
        self.box.addWidget(self.members_title)
        self.box.addSpacing(6)
        self.box.addWidget(self.none)
        self.box.addLayout(self.members)
        self.box.addStretch(1)
        self.record = None

    def show_record(self, team, animate=True):
        lib = store.library
        self.record = team
        universe = lib.team_universe(team)
        self.head(catalog.team_label(team.name), "")
        self.facts.show_rows([
            ("Created by", team.founder),
            ("Characters", str(team.size) if team.size is not None else None),
            ("Universe", universe.name if universe else None),
        ])
        m = team.matchup
        self.compare.setVisible(bool(m))
        if m:
            other = lib.teams[m.right_team if m.left_team == team.id else m.left_team]
            self.compare.setText(f"Compare with {catalog.team_label(other.name)}")
            self.compare.setAccessibleName(self.compare.text())
            self.compare.updateGeometry()
        clear(self.members)
        people = lib.members(team)
        self.none.setVisible(not people)
        for c in people:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            link = Link(c.title)
            link.clicked.connect(lambda _=False, c=c: self.go.emit(c.universe.key, c.id))
            line.addWidget(link)
            line.addWidget(Label(c.subtitle, SMALL, tone="text2"), 1)
            self.members.addWidget(row)

    def recolour(self):
        pass


class BrowsePage(QWidget):
    go = pyqtSignal(str, object)

    def __init__(self, masthead, columns, summary, haystack, detail, noun, tools=()):
        super().__init__()
        self.noun, self.masthead, self.detail = noun, masthead, detail
        self.table = RecordTable(columns, summary, haystack, noun.capitalize())
        self.search = SearchField(f"Search {noun}")
        self.empty = Message()
        self.empty.action.connect(self._clear)

        self.tools = Surface("bottom")
        self.tools_box = QGridLayout(self.tools)
        self.tools_box.setSpacing(12)
        self.tool_widgets = list(tools)

        self.results = QWidget()
        self.results_stack = QStackedLayout(self.results)
        self.results_stack.addWidget(self.table)
        self.results_stack.addWidget(self.empty)

        self.list_side = Surface()
        left = QVBoxLayout(self.list_side)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(0)
        left.addWidget(self.tools)
        left.addWidget(self.results, 1)

        body = Surface()
        self.split = QHBoxLayout(body)
        self.split.setContentsMargins(0, 0, 0, 0)
        self.split.setSpacing(0)
        self.split.addWidget(self.list_side, 1)
        self.split.addWidget(detail)
        self.loaded = Loaded(body)

        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(0)
        self.column.addWidget(masthead)
        self.column.addWidget(self.loaded, 1)

        self.stacked, self.reading = None, False
        self.search.textChanged.connect(lambda _: self.apply())
        self.table.picked.connect(lambda r: detail.show_record(r))
        self.table.opened.connect(self._open)
        detail.go.connect(self.go)
        detail.back.connect(self.close_detail)
        store.changed.connect(self.refresh)
        theme.changed.connect(self._recolour)

    # ---- content, provided by subclasses
    def records(self):
        raise NotImplementedError

    def keep(self, _record):
        return True

    def after_refresh(self):
        pass

    # ---- behaviour
    def refresh(self):
        if not store.library:
            return
        current = self.table.current()
        self.table.set_records(self.records())
        self.after_refresh()
        self.apply()
        self.table.select(current.id if current else None) or self.table.select()

    def apply(self):
        self.table.set_filter(self.search.text(), self.keep)
        if not store.library:
            return
        if self.table.visible():
            self.results_stack.setCurrentWidget(self.table)
            if not self.table.current():
                self.table.select()
        else:
            query = self.search.text().strip()
            self.empty.show_message(f"No match for \"{query}\"" if query else f"No {self.noun} here yet",
                                    self.empty_hint() if query else "", "Clear search" if query else None)
            self.results_stack.setCurrentWidget(self.empty)

    def empty_hint(self):
        return "Try fewer letters or a different spelling."

    def _clear(self):
        self.search.clear()
        self.search.setFocus()

    def open(self, record_id):
        self.search.clear()
        self.table.select(record_id)
        if self.stacked:
            self._open(self.table.current())

    def _open(self, record):
        if self.stacked and record:
            self.reading = True
            self._arrange()
            self.detail.back_button.setFocus(Qt.OtherFocusReason)

    def close_detail(self):
        if self.stacked and self.reading:
            self.reading = False
            self._arrange()
            self.table.setFocus(Qt.OtherFocusReason)
            return True
        return False

    def _recolour(self):
        self.detail.recolour()

    def focus_first(self):
        self.table.setFocus(Qt.OtherFocusReason)

    # ---- layout
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self):
        w, h = self.width(), self.height()
        stacked = w < SPLIT
        compact = w < 720
        if stacked != self.stacked:
            self.stacked = stacked
            if not stacked:
                self.reading = False
        self.table.set_stacked(compact)
        self.list_side.setVisible(not (stacked and self.reading))
        self.detail.setVisible(not stacked or self.reading)
        self.detail.fit(stacked, compact)
        self.masthead.setVisible(not (compact and self.reading))
        self.masthead.setFixedHeight(96 if compact or h < 600 else 152 if h < 1000 else 184)
        if stacked:
            self.detail.setMinimumWidth(0)
            self.detail.setMaximumWidth(16777215)
        else:
            self.detail.setFixedWidth(340 if w < 1180 else 380 if w < WIDEST else 440)
        side = max(0, (w - WIDEST) // 2)
        self.loaded.setContentsMargins(side, 0, side, 0)
        self.masthead.set_side(side)
        self._tools(compact)

    def _tools(self, compact):
        box = self.tools_box
        # Pulled left so the first segment's label, not its fill, sits on the page's text edge.
        box.setContentsMargins(16 if compact else 9, 12, 16, 12)
        widgets = [t for t in self.tool_widgets if not t.property("compactOnly") or compact]
        for t in self.tool_widgets:
            t.setVisible(t in widgets)
        for w in self.tool_widgets + [self.search]:
            box.removeWidget(w)
        for i in range(4):
            box.setColumnStretch(i, 0)
        if compact:
            for row, w in enumerate(widgets):
                w.setSizePolicy(w.sizePolicy().Expanding, w.sizePolicy().Fixed)
                box.addWidget(w, row, 0)
            box.addWidget(self.search, len(widgets), 0)
            box.setColumnStretch(0, 1)
            self.search.setMaximumWidth(16777215)
        else:
            for col, w in enumerate(widgets):
                w.setSizePolicy(w.sizePolicy().Maximum, w.sizePolicy().Fixed)
                box.addWidget(w, 0, col)
            box.setColumnStretch(len(widgets), 1)
            box.addWidget(self.search, 0, len(widgets) + 1)
            self.search.setMaximumWidth(280)
            self.search.setMinimumWidth(200)


class RosterPage(BrowsePage):
    def __init__(self, universe):
        self.universe = universe
        self.role = Segmented((("all", "All"), ("Protagonist", "Protagonists"), ("Antagonist", "Antagonists")),
                              "Role")
        self.tabs = Segmented([(u.key, u.name) for u in catalog.UNIVERSES], "Universe")
        self.tabs.setProperty("compactOnly", True)
        alias_leads = universe.leads_with == "alias"
        team = lambda c: catalog.team_label(getattr(store.library.team_of(c), "name", ""))
        super().__init__(
            Masthead(universe.name, universe.art, universe.focus),
            (Column("Name", lambda c: c.name, 1.25, lead=not alias_leads),
             Column("Alias", lambda c: c.alias, 1.25, lead=alias_leads),
             Column("Team", team, 1.1, keep=560),
             Column("First seen", lambda c: str(c.year or ""), 0.7, sort=lambda c: c.year or 0),
             Column("Creator", lambda c: c.creator or "Not recorded", 1.1, keep=680)),
            lambda c: (c.title, c.subtitle or team(c), c.role),
            lambda c: f"{c.name} {c.alias} {team(c)} {c.creator or ''} {c.year}",
            CharacterDetail(), "characters", (self.tabs, self.role))
        self.role.changed.connect(lambda _: self.apply())
        self.tabs.select(universe.key)
        self.tabs.changed.connect(self._switch)
        self._recolour()
        self.refresh()

    def _switch(self, key):
        self.tabs.select(self.universe.key)
        self.go.emit(key, None)

    def _recolour(self):
        self.table.accent = theme.t.universe(self.universe.key)
        super()._recolour()

    def records(self):
        return store.library.in_universe(self.universe)

    def keep(self, c):
        return self.role.value in ("all", c.role)

    def after_refresh(self):
        people = self.records()
        heroes = sum(c.role == "Protagonist" for c in people)
        self.role.set_counts({"all": len(people), "Protagonist": heroes, "Antagonist": len(people) - heroes})
        teams = {id(store.library.team_of(c)) for c in people}
        self.masthead.set_note(f"{len(people)} characters in {len(teams)} teams")

    def empty_hint(self):
        words = self.search.text().casefold().split()
        for u in catalog.UNIVERSES:
            if u is self.universe or not words:
                continue
            for c in store.library.in_universe(u):
                if all(w in f"{c.name} {c.alias}".casefold() for w in words):
                    return f"{c.title} is in {u.name}."
        if self.role.value != "all":
            return f"Only {self.role.value.lower()}s are showing. Switch to All to search everyone."
        return super().empty_hint()

    def open(self, record_id):
        self.role.select("all")
        self.apply()
        super().open(record_id)


class TeamsPage(BrowsePage):
    def __init__(self):
        universe = lambda t: getattr(store.library.team_universe(t), "name", "")
        super().__init__(
            Masthead("Teams", *TEAMS_ART),
            (Column("Name", lambda t: catalog.team_label(t.name), 1.4, lead=True),
             Column("Created by", lambda t: t.founder, 1.3),
             Column("Characters", lambda t: str(t.size if t.size is not None else ""), 0.7,
                    numeric=True, sort=lambda t: t.size or 0),
             Column("Universe", universe, 0.9, keep=520)),
            lambda t: (catalog.team_label(t.name), f"Created by {t.founder}", universe(t)),
            lambda t: f"{t.name} {catalog.team_label(t.name)} {t.founder} {universe(t)}",
            TeamDetail(), "teams")
        self._recolour()
        self.refresh()

    def records(self):
        return store.library.teams.values()

    def _recolour(self):
        self.table.accent = theme.t.universe(None)
        super()._recolour()

    def after_refresh(self):
        self.masthead.set_note(f"{len(store.library.teams)} alliances")
