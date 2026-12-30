"""The portal's artwork: decoded off the main thread, scaled down, cropped to a focal point."""
from PyQt5.QtCore import QObject, QRectF, QRunnable, QSize, Qt, QThreadPool, pyqtSignal
from PyQt5.QtGui import QImage, QImageReader

from .config import ROOT

_LIMIT = 2200  # px wide, enough for a full-width panel on a 2x laptop display


class _Library(QObject):
    ready = pyqtSignal(str, QImage)

    def __init__(self):
        super().__init__()
        self._images, self._asked = {}, set()
        self.ready.connect(self._keep)

    def _keep(self, name, image):
        self._images[name] = image

    def get(self, name):
        """The image if it is decoded, else None; `ready` fires when it arrives."""
        if name not in self._images and name not in self._asked:
            self._asked.add(name)
            QThreadPool.globalInstance().start(_Decode(name, self))
        image = self._images.get(name)
        return image if image is not None and not image.isNull() else None


class _Decode(QRunnable):
    def __init__(self, name, library):
        super().__init__()
        self.name, self.library = name, library

    def run(self):
        reader = QImageReader(str(ROOT / self.name))
        size = reader.size()
        if size.width() > _LIMIT:
            reader.setScaledSize(QSize(_LIMIT, round(size.height() * _LIMIT / size.width())))
        self.library.ready.emit(self.name, reader.read().convertToFormat(QImage.Format_RGB32))


library = _Library()


class Crop:
    """Covers a rectangle with an image, keeping `focus` in view, and remembers the scaled copy."""

    ROOM = 1.05  # spare pixels so a hover zoom stays sharp

    def __init__(self, name, focus):
        self.name, self.focus = name, focus
        self._key, self._scaled = None, None

    def draw(self, painter, rect, zoom=1.0):
        image = library.get(self.name)
        if image is None or rect.isEmpty():
            return False
        rect = QRectF(rect)
        dpr = painter.device().devicePixelRatioF()
        scale = max(rect.width() / image.width(), rect.height() / image.height())
        key = (round(image.width() * scale), dpr)
        if key != self._key:
            wide = min(image.width(), round(image.width() * scale * dpr * self.ROOM))
            self._scaled = image if wide >= image.width() else image.scaledToWidth(wide, Qt.SmoothTransformation)
            self._key = key
        src = self._scaled
        k = max(rect.width() / src.width(), rect.height() / src.height()) * zoom
        w, h = rect.width() / k, rect.height() / k
        x = min(max(self.focus[0] * src.width() - w / 2, 0), src.width() - w)
        y = min(max(self.focus[1] * src.height() - h / 2, 0), src.height() - h)
        painter.setRenderHint(painter.SmoothPixmapTransform)
        painter.drawImage(rect, src, QRectF(x, y, w, h))
        return True
