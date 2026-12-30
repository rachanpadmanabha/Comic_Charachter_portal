"""Loads the library once, off the main thread, and tells the pages when it changes."""
from PyQt5.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal

from . import data


class Task(QRunnable):
    """Runs one function on a worker thread and reports back on the main thread."""

    class Signals(QObject):
        done = pyqtSignal(object)
        failed = pyqtSignal(object)

    _live = set()

    def __init__(self, work, done, failed):
        super().__init__()
        self.setAutoDelete(False)
        self.work, self.signals = work, Task.Signals()
        self.signals.done.connect(done)
        self.signals.failed.connect(failed)
        for signal in (self.signals.done, self.signals.failed):
            signal.connect(lambda *_: Task._live.discard(self))
        Task._live.add(self)
        QThreadPool.globalInstance().start(self)

    def run(self):
        try:
            result = self.work()
        except data.PortalError as error:
            self.signals.failed.emit(error)
        except Exception as error:  # a worker must never take the window down with it
            self.signals.failed.emit(data.PortalError("Something went wrong", str(error)))
        else:
            self.signals.done.emit(result)


class Store(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.library, self.error, self.loading = None, None, False

    def load(self):
        if self.loading:
            return
        self.loading, self.error = True, None
        self.changed.emit()
        Task(data.load_library, self._loaded, self._failed)

    def _loaded(self, library):
        self.library, self.loading, self.error = library, False, None
        self.changed.emit()

    def _failed(self, error):
        self.loading, self.error = False, error
        self.changed.emit()


store = Store()
