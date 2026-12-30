"""Starts the portal on a given page."""
import sys

from PyQt5.QtCore import QCoreApplication, QSettings, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from .config import ROOT
from .macos import ignore_launch_arguments


def create_app(argv=None):
    ignore_launch_arguments()
    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("Comic Character Portal")
    app.setWindowIcon(QIcon(str(ROOT / "home.png")))
    app.setStyle("Fusion")  # the native macOS style ignores half of a stylesheet
    from .theme import load_fonts, theme
    load_fonts()
    theme.load()
    return app


def run(page="home", payload=None):
    app = create_app()
    from .store import store
    from .window import PortalWindow
    window = PortalWindow()
    settings = QSettings("ComicCharacterPortal", "Portal")
    if not (settings.value("geometry") and window.restoreGeometry(settings.value("geometry"))):
        area = app.primaryScreen().availableGeometry()
        window.resize(min(1320, area.width() - 80), min(840, area.height() - 80))
    window.go(page, payload)
    store.load()
    window.show()
    app.aboutToQuit.connect(lambda: settings.setValue("geometry", window.saveGeometry()))
    return app.exec_()
