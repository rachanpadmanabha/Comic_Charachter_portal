"""Write the copy of the site that is safe to publish: no character pictures, no caches.

    python web/tools/public.py <new folder>

Only the files named here are copied, so nothing from web/private can slip in.
"""
import re
import shutil
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent
FILES = ["app.js", "data.js", "styles.css", "LICENSES.txt", "fonts/OFL.txt",
         "fonts/display.woff2", "fonts/medium.woff2", "fonts/semibold.woff2", "fonts/text.woff2"]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    if out.exists():
        sys.exit(f"{out} already exists. Pick a new folder.")
    (out / "fonts").mkdir(parents=True)
    for name in FILES:
        shutil.copyfile(WEB / name, out / name)
    page, cut = re.subn(r'<script src="private/art\.js"[^>]*></script>\n', "", (WEB / "index.html").read_text())
    assert cut == 1, "index.html no longer loads private/art.js the way this script expects"
    (out / "index.html").write_text(page)
    (out / ".nojekyll").touch()
    print(f"{len(FILES) + 2} files in {out}")


if __name__ == "__main__":
    main()
