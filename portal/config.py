"""Paths and database settings.

The database defaults are the ones the portal has always used. Each can be overridden
with an environment variable, so nobody has to edit source to use another MySQL account.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "portal" / "assets" / "fonts"
ICONS = ROOT / "portal" / "assets" / "icons"
GAME = ROOT / "space_invader.py"


def database():
    env = os.environ.get
    return {
        "host": env("PORTAL_DB_HOST", "localhost"),
        "port": int(env("PORTAL_DB_PORT", "3306")),
        "user": env("PORTAL_DB_USER", "root"),
        "password": env("PORTAL_DB_PASSWORD", ""),
        "database": env("PORTAL_DB_NAME", "portal"),
    }
