# Comic Character Portal

A desktop app for browsing characters from Marvel, DC, anime and manhwa, and putting any two of them head to head.

![Typing two names on the Versus page to compare Flash with Monkey D Luffy](docs/versus.gif)

## What it does

- **Browse** 117 characters across four universes, with search, filters and sorting.
- **Compare** any two on seven stats: pick one of 16 ready matchups, type two names, or press **Surprise me**.
- **Follow the links** between characters, their teams and their rivals.
- **Add** characters, stats and teams from the admin area.
- **Take a break** with Space Invaders, in the top bar.

It has a dark and a light theme, works from the keyboard, and rearranges itself from a narrow window to a very wide one.

| Home | Characters |
|---|---|
| ![Home page laid out like a comic page](docs/home.jpg) | ![DC characters with Superman's stats](docs/characters.jpg) |

## Web version

`web/` is the same portal as a website: 921 characters, search, filters, teams and any-two
comparisons. It is live at <https://rachanpadmanabha.github.io/Comic_Charachter_portal/>, and needs no
database or build step: you can also open `web/index.html` in a browser.

- `web/tools/roster.txt` holds the hand-scored characters, `web/tools/build.py` writes `web/data.js`.
- Character pictures are not in this repository. They live in `web/private/`, which git ignores.
  Without that folder every character gets a lettered panel, and visitors can add their own
  picture, which stays in their browser.
- The site's "How the scores work" page lists every source, and `web/LICENSES.txt` has the licences.
- `python web/tools/public.py <new folder>` writes a copy without any pictures, ready to publish.

## Run it

You need Python 3.8 or newer and a running MySQL server.

```sh
pip install -r requirements.txt
python setup_database.py
python homepage.py
```

`setup_database.py` imports the characters and asks you to choose an admin account. It is safe to run again.

The app connects to `localhost:3306` as `root` with no password. To change that, set any of these first:

| Variable | Default |
|---|---|
| `PORTAL_DB_HOST` | `localhost` |
| `PORTAL_DB_PORT` | `3306` |
| `PORTAL_DB_USER` | `root` |
| `PORTAL_DB_PASSWORD` | empty |
| `PORTAL_DB_NAME` | `portal` |

## Shortcuts

| Keys | Action |
|---|---|
| Ctrl+1 to Ctrl+7 | Go to a page |
| Ctrl+F | Search, or change the first fighter on Versus |
| Ctrl+Shift+A | Admin |
| F5 | Reload from the database |

On a Mac, use Cmd instead of Ctrl.

## How it's built

Python, PyQt5 and MySQL. The game uses Pygame.

| Folder | What's in it |
|---|---|
| `portal/` | The app: `data.py` talks to MySQL, `pages/` has the screens, `ui/` has the shared parts |
| `Extras/` | The database export, diagrams and slides from the original project |
| `legacy/` | Scripts from the 2021 version that are no longer used |

## Credits

- The original app was a two-person college database project, made in 2021.
- The interface was redesigned and rebuilt in December 2026, with a web version added in January 2027.
- Fonts: Barlow and Barlow Condensed, SIL Open Font License. Icons: Lucide, ISC License.
- Characters and artwork belong to their respective owners.
