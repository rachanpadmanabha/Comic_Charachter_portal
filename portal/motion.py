"""Motion. Every animation answers an action, eases out, and can be interrupted midway.

Nothing started from the keyboard animates, and nothing animates at all when the system
asks for reduced motion.
"""
import os
import subprocess
import sys
from functools import lru_cache

from PyQt5.QtCore import QEasingCurve, QPointF, QVariantAnimation


def _curve(x1, y1, x2, y2):
    c = QEasingCurve(QEasingCurve.BezierSpline)
    c.addCubicBezierSegment(QPointF(x1, y1), QPointF(x2, y2), QPointF(1, 1))
    return c


EASE_OUT = _curve(0.23, 1, 0.32, 1)
EASE_IN_OUT = _curve(0.77, 0, 0.175, 1)

PRESS, HOVER, MOVE, REVEAL = 120, 150, 220, 280


@lru_cache(maxsize=1)
def reduced():
    override = os.environ.get("PORTAL_REDUCE_MOTION")
    if override is not None:
        return override not in ("", "0", "false")
    try:
        if sys.platform == "darwin":
            out = subprocess.run(["defaults", "read", "com.apple.universalaccess", "reduceMotion"],
                                 capture_output=True, text=True, timeout=1)
            return out.stdout.strip() == "1"
        if sys.platform == "win32":
            import ctypes
            enabled = ctypes.c_int(1)
            ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
            return not enabled.value
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
                             capture_output=True, text=True, timeout=1)
        return out.stdout.strip() == "false"
    except (OSError, subprocess.SubprocessError):
        return False


class Tween(QVariantAnimation):
    """A number that moves to new targets from wherever it currently is."""

    def __init__(self, owner, ms=HOVER, value=0.0, easing=EASE_OUT, on_change=None):
        super().__init__(owner)
        self.value, self.target, self._on_change = float(value), float(value), on_change or owner.update
        self.setDuration(ms)
        self.setEasingCurve(easing)
        self.valueChanged.connect(self._step)

    def _step(self, value):
        self.value = float(value)
        self._on_change()

    def to(self, target, animate=True):
        target = float(target)
        if target == self.target and (animate or self.value == target):
            return
        self.stop()
        self.target = target
        if not animate or reduced():
            self.value = target
            self._on_change()
            return
        self.setStartValue(self.value)
        self.setEndValue(target)
        self.start()
