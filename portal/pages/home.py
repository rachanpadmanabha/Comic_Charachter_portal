"""Home: a comic page whose panels are the ways into the portal."""
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QVBoxLayout, QWidget

from ..catalog import DUELS, TEAM_DUELS, UNIVERSES
from ..store import store
from ..ui.layout import Scroll
from ..ui.panels import Board

VERSUS_ART = ("versus.png", (0.5, 0.46))
TEAMS_ART = ("dcc.jpg", (0.50, 0.40))


class HomePage(QWidget):
    go = pyqtSignal(str, object)

    def __init__(self):
        super().__init__()
        panels = [(u.key, u.name, u.key, u.art, u.focus) for u in UNIVERSES]
        panels.append(("versus", "Versus", None, *VERSUS_ART))
        panels.append(("teams", "Teams", None, *TEAMS_ART))
        self.board = Board(panels)
        self.board.chosen.connect(lambda key: self.go.emit(key, None))
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(Scroll(self.board))
        self.board.panels["versus"].set_note(f"{len(DUELS + TEAM_DUELS)} matchups, or pick any two")
        store.changed.connect(self.refresh)

    def refresh(self):
        if store.library:
            for u in UNIVERSES:
                self.board.panels[u.key].set_note(f"{len(store.library.in_universe(u))} characters")
            self.board.panels["teams"].set_note(f"{len(store.library.teams)} alliances")

    def focus_first(self):
        self.board.panels["marvel"].setFocus()
