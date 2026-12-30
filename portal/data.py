"""Everything that talks to MySQL. No Qt in here, so it can run on a worker thread."""
import hashlib
import hmac
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from . import catalog
from .config import database


@dataclass(frozen=True)
class Character:
    id: int
    role: str  # "Protagonist" or "Antagonist"
    publisher_id: int
    team_id: Optional[int]
    name: str
    alias: str
    year: Optional[int]
    creator: Optional[str]
    rival_id: Optional[int]
    stats: Optional[Tuple[int, ...]]

    @property
    def universe(self):
        return catalog.BY_PUBLISHER.get(self.publisher_id)

    @property
    def title(self):
        lead = self.universe.leads_with if self.universe else "alias"
        return (self.alias if lead == "alias" else self.name) or self.name or self.alias

    @property
    def subtitle(self):
        other = self.name if self.title == self.alias else self.alias
        return "" if other == self.title else other or ""


@dataclass(frozen=True)
class Team:
    id: int
    name: str
    founder: str
    size: Optional[int]

    @property
    def matchup(self):
        line = catalog.LINEUPS.get(self.id)
        return line[2] if line else None


@dataclass(frozen=True)
class Fighter:
    """One side of a comparison: a character, a team average, or a stand-in."""
    title: str
    subtitle: str
    universe: Optional[str]
    stats: Optional[Tuple[float, ...]]
    members: Tuple[str, ...] = ()
    known: bool = True


@dataclass
class Library:
    characters: Dict[int, Character] = field(default_factory=dict)
    teams: Dict[int, Team] = field(default_factory=dict)
    publishers: List[Tuple[int, str]] = field(default_factory=list)
    next_ids: Dict[str, int] = field(default_factory=dict)

    def in_universe(self, universe):
        return [c for c in self.characters.values() if c.publisher_id == universe.publisher_id]

    def team_of(self, character):
        # The team line-ups the Versus page has always used win over Team_id. Databases imported
        # before the export was corrected still file Jahad's Army under FUG Slayers.
        return self.teams.get(catalog.TEAM_OF.get(character.id, character.team_id))

    def members(self, team):
        return [c for c in self.characters.values() if c.universe and self.team_of(c) is team]

    def team_universe(self, team):
        for c in self.members(team):
            return c.universe
        line = catalog.LINEUPS.get(team.id)
        return catalog.BY_KEY[line[0]] if line else None

    def rivals(self, character):
        if character.role == "Antagonist":
            rival = self.characters.get(character.rival_id)
            return [rival] if rival and rival.universe else []
        return [c for c in self.characters.values()
                if c.role == "Antagonist" and c.rival_id == character.id and c.universe]

    # ---- comparisons -------------------------------------------------------------

    def fighter(self, character):
        u = character.universe
        return Fighter(character.title, character.subtitle, u.key if u else None, character.stats)

    def team_fighter(self, team):
        universe, ids, _ = catalog.LINEUPS[team.id]
        members = [self.characters[i] for i in ids if i in self.characters]
        rows = [c.stats for c in members if c.stats]
        mean = tuple(sum(col) / len(rows) for col in zip(*rows)) if rows else None
        return Fighter(catalog.team_label(team.name), f"Average of {len(rows)} members",
                       universe, mean, tuple(c.title for c in members))

    def matchup(self, m):
        if m.is_team:
            return (self.team_fighter(self.teams[m.left_team]),
                    self.team_fighter(self.teams[m.right_team]))
        return (self.fighter(self.characters[m.left[0]]),
                self.fighter(self.characters[m.right[0]]))

    def surprise(self, avoid=()):
        """Two random characters from different universes, neither of them in `avoid`."""
        by_universe = {}
        for c in self.characters.values():
            if c.stats and c.universe and c.title not in avoid:
                by_universe.setdefault(c.universe.key, []).append(c)
        # The universe is drawn first, so a small one comes up as often as a large one.
        if len(by_universe) < 2:
            return None
        return tuple(random.choice(by_universe[key]) for key in random.sample(sorted(by_universe), 2))

    def find(self, text):
        """A fighter by alias, name or team name. Protagonists win ties, as before."""
        want = " ".join(text.split()).casefold()
        if not want:
            return None
        people = sorted(self.characters.values(), key=lambda c: c.role != "Protagonist")
        for c in people:
            if want in (c.alias.casefold(), c.name.casefold()):
                return self.fighter(c)
        for team_id in catalog.LINEUPS:
            team = self.teams.get(team_id)
            if team and want == catalog.team_label(team.name).casefold():
                return self.team_fighter(team)
        return None


def inverse_of(name, other):
    """The portal's rule for an unknown name: the opponent's stats turned upside down."""
    top = [catalog.STAT_MAX] * 6 + [catalog.TIER_MAX + 1]
    stats = tuple(max(0, t - s) for t, s in zip(top, other.stats))
    return Fighter(name, f"Not in the portal. Shown as the inverse of {other.title}",
                   None, stats, known=False)


# ---- queries ---------------------------------------------------------------------

class PortalError(Exception):
    """A database problem in words the person using the portal can act on."""

    def __init__(self, title, detail, code=None):
        super().__init__(title)
        self.title, self.detail, self.code = title, detail, code


def _explain(error):
    cfg, code = database(), getattr(error, "errno", None)
    where = f"{cfg['host']}:{cfg['port']}"
    known = {
        2003: ("Can't reach the database", f"Nothing is answering at {where}. Start MySQL, then try again."),
        2002: ("Can't reach the database", f"Nothing is answering at {where}. Start MySQL, then try again."),
        1045: ("The database refused the login", f"MySQL turned away user \"{cfg['user']}\". Check PORTAL_DB_USER and PORTAL_DB_PASSWORD."),
        1698: ("The database refused the login", f"MySQL turned away user \"{cfg['user']}\". Check PORTAL_DB_USER and PORTAL_DB_PASSWORD."),
        1049: (f"There is no \"{cfg['database']}\" database", "Run: python setup_database.py"),
        1146: ("A table is missing", f"{getattr(error, 'msg', error)}."),
        1062: ("That ID is taken", "Another record already uses this ID. Pick a different one."),
        1452: ("That link doesn't exist", "The publisher, team or character you chose is no longer in the database."),
        1406: ("Too long", "One of the values is longer than its column allows."),
    }
    title, detail = known.get(code, ("The database reported a problem", str(getattr(error, "msg", error))))
    return PortalError(title, detail, code)


def connect(create=False):
    """`create` makes the database first if it isn't there. Only setup_database.py wants that."""
    try:
        import mysql.connector as connector  # slow to import, so it loads on the worker
    except ImportError:
        raise PortalError("The MySQL driver isn't installed", "Run: pip install -r requirements.txt")
    try:
        if not create:
            return connector.connect(connection_timeout=5, **database())
        account = database()
        name = account.pop("database")
        db = connector.connect(connection_timeout=5, **account)
        db.cursor().execute(f"CREATE DATABASE IF NOT EXISTS `{name}`")
        db.database = name
        return db
    except connector.Error as error:
        raise _explain(error) from error


def _run(work):
    db = connect()
    import mysql.connector as connector
    try:
        return work(db, db.cursor(buffered=True))
    except connector.Error as error:
        raise _explain(error) from error
    finally:
        db.close()


def load_library():
    def work(_db, cur):
        lib = Library()
        columns = ", ".join(f"`{s}`" for s in catalog.STATS)
        cur.execute(f"SELECT Protagonist_id, Antagonist_id, {columns} FROM STATS")
        hero_stats, villain_stats = {}, {}
        for pro, ant, *values in cur.fetchall():
            values = tuple(v or 0 for v in values)
            if pro != catalog.PLACEHOLDER_PROTAGONIST:
                hero_stats.setdefault(pro, values)
            if ant != catalog.PLACEHOLDER_ANTAGONIST:
                villain_stats.setdefault(ant, values)

        cur.execute("SELECT Protagonist_id, Publisher_id, Team_id, Name, Alias, Appearance, Creator"
                    " FROM PROTAGONIST ORDER BY Protagonist_id")
        top = {"protagonist": 1000, "antagonist": 2000, "team": 100}
        for cid, pub, team, name, alias, year, creator in cur.fetchall():
            top["protagonist"] = max(top["protagonist"], cid)
            if cid != catalog.PLACEHOLDER_PROTAGONIST:
                lib.characters[cid] = Character(cid, "Protagonist", pub, team, name or "", alias or "",
                                                year, creator, None, hero_stats.get(cid))

        cur.execute("SELECT Antagonist_id, Publisher_id, Team_id, Protagonist_id, Name, Alias, Appearance"
                    " FROM ANTAGONIST ORDER BY Antagonist_id")
        for cid, pub, team, rival, name, alias, year in cur.fetchall():
            top["antagonist"] = max(top["antagonist"], cid)
            if cid != catalog.PLACEHOLDER_ANTAGONIST:
                lib.characters[cid] = Character(cid, "Antagonist", pub, team, name or "", alias or "",
                                                year, None, rival, villain_stats.get(cid))

        # In ALLIANCE the founder is stored under Name and the team's own name under Created.
        cur.execute("SELECT Team_id, Name, Created, No_Of_Characters FROM ALLIANCE ORDER BY Team_id")
        for tid, founder, name, size in cur.fetchall():
            top["team"] = max(top["team"], tid)
            lib.teams[tid] = Team(tid, name or "", founder or "", size)

        cur.execute("SELECT Publisher_id, Publisher_name FROM PUBLISHER ORDER BY Publisher_id")
        lib.publishers = [(pid, name) for pid, name in cur.fetchall()]
        lib.next_ids = {k: v + 1 for k, v in top.items()}
        return lib
    return _run(work)


_ROUNDS = 600_000


def hash_password(password, salt=None, rounds=_ROUNDS):
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
    return f"pbkdf2${rounds}${salt.hex()}${digest.hex()}"


def password_matches(password, stored):
    """Accounts made by setup_database.py are hashed. Older ones hold the password itself."""
    if stored.startswith("pbkdf2$"):
        _, rounds, salt, _ = stored.split("$")
        expected = hash_password(password, bytes.fromhex(salt), int(rounds))
    else:
        expected = password
    return hmac.compare_digest(expected.encode(), stored.encode())


def check_admin(admin_id, password):
    def work(_db, cur):
        cur.execute("SELECT password FROM admin WHERE admin_id = %s", (admin_id,))
        row = cur.fetchone()
        return bool(row and row[0]) and password_matches(password, row[0])
    return _run(work)


def _insert(sql, values):
    def work(db, cur):
        cur.execute(sql, values)
        db.commit()
        return True
    return _run(work)


def add_protagonist(id, publisher_id, team_id, name, alias, year, creator):
    return _insert(
        "INSERT INTO PROTAGONIST (Protagonist_id, Publisher_id, Team_id, Name, Alias, Appearance, Creator)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s)", (id, publisher_id, team_id, name, alias, year, creator))


def add_antagonist(id, publisher_id, team_id, rival_id, name, alias, year):
    return _insert(
        "INSERT INTO ANTAGONIST (Antagonist_id, Publisher_id, Team_id, Protagonist_id, Name, Alias, Appearance)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s)", (id, publisher_id, team_id, rival_id, name, alias, year))


def add_stats(character_id, role, values):
    pair = ((character_id, catalog.PLACEHOLDER_ANTAGONIST) if role == "Protagonist"
            else (catalog.PLACEHOLDER_PROTAGONIST, character_id))
    columns = ", ".join(f"`{s}`" for s in catalog.STATS)
    return _insert(
        f"INSERT INTO STATS (Protagonist_id, Antagonist_id, {columns})"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", pair + tuple(values))


def add_team(id, name, founder, size):
    return _insert("INSERT INTO ALLIANCE (Team_id, Name, Created, No_Of_Characters)"
                   " VALUES (%s, %s, %s, %s)", (id, founder, name, size))
