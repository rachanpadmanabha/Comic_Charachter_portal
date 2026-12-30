"""Fixed content: the four universes and the sixteen matchups on the Versus page."""
from dataclasses import dataclass
from typing import Optional, Tuple

STATS = ("Intelligence", "Strength", "Speed", "Durability", "Power", "Combat", "Tier")
STAT_MAX = 100
TIER_MAX = 7

# STATS rows need both a protagonist and an antagonist, so the database keeps one dummy
# row on each side ("NULL", 9999). They are plumbing, never characters.
PLACEHOLDER_PROTAGONIST = 1067
PLACEHOLDER_ANTAGONIST = 2052


@dataclass(frozen=True)
class Universe:
    key: str
    publisher_id: int
    name: str
    art: str
    focus: Tuple[float, float]  # the point of the artwork that must survive any crop
    leads_with: str  # comics fans know the alias, anime and manhwa readers know the name


UNIVERSES = (
    Universe("marvel", 2, "Marvel", "deadpool.jpg", (0.47, 0.44), "alias"),
    Universe("dc", 1, "DC", "dccc.jpg", (0.50, 0.30), "alias"),
    Universe("anime", 3, "Anime", "animeak.jpg", (0.48, 0.48), "name"),
    Universe("manhwa", 4, "Manhwa", "tog.jpg", (0.80, 0.40), "name"),
)
BY_KEY = {u.key: u for u in UNIVERSES}
BY_PUBLISHER = {u.publisher_id: u for u in UNIVERSES}


@dataclass(frozen=True)
class Matchup:
    key: str
    label: str
    universe: str
    left: Tuple[int, ...]  # character ids; more than one means a team average
    right: Tuple[int, ...]
    left_team: Optional[int] = None
    right_team: Optional[int] = None

    @property
    def is_team(self):
        return self.left_team is not None


def _ids(first, last):
    return tuple(range(first, last + 1))


DUELS = (
    Matchup("batman-bane", "Batman vs Bane", "dc", (1001,), (2001,)),
    Matchup("robin-psimon", "Robin vs Psimon", "dc", (1008,), (2008,)),
    Matchup("deadshot-batman", "Deadshot vs Batman", "dc", (1016,), (1001,)),
    Matchup("cap-thanos", "Captain America vs Thanos", "marvel", (1022,), (2013,)),
    Matchup("spiderman-venom", "Spider-Man vs Venom", "marvel", (1028,), (2019,)),
    Matchup("rock-kokushibo", "Rock Pillar vs Kokushibo", "anime", (1033,), (2024,)),
    Matchup("kyoraku-stark", "8th Division Captain vs Coyote Stark", "anime", (1049,), (2030,)),
    Matchup("luffy-akainu", "Luffy vs Akainu", "anime", (1056,), (2041,)),
)

TEAM_DUELS = (
    Matchup("league-doom", "Justice League vs Legion of Doom", "dc",
            _ids(1001, 1007), _ids(2001, 2007), 101, 102),
    Matchup("titans-five", "Teen Titans vs Fearsome Five", "dc",
            _ids(1008, 1015), _ids(2008, 2012), 103, 104),
    Matchup("avengers-order", "Avengers vs Black Order", "marvel",
            _ids(1022, 1027), _ids(2013, 2018), 106, 107),
    Matchup("defenders-carnage", "Defenders vs Carnage Family", "marvel",
            _ids(1028, 1032), _ids(2019, 2023), 108, 109),
    Matchup("pillars-moon", "The Pillars vs Upper Moon", "anime",
            _ids(1033, 1041), _ids(2024, 2029), 110, 111),
    Matchup("gotei-espada", "Gotei 13 vs Espada", "anime",
            _ids(1042, 1054), _ids(2030, 2039), 112, 113),
    Matchup("yonko-admirals", "Yonko vs Navy Admirals", "anime",
            _ids(1055, 1059), _ids(2040, 2044), 114, 115),
    Matchup("fug-jahad", "FUG Slayers vs Jahad's Army", "manhwa",
            _ids(1060, 1066), _ids(2045, 2051), 117, 116),
)
MATCHUPS = {m.key: m for m in DUELS + TEAM_DUELS}

# team id -> (universe key, line-up, matchup)
LINEUPS = {}
for _m in TEAM_DUELS:
    LINEUPS[_m.left_team] = (_m.universe, _m.left, _m)
    LINEUPS[_m.right_team] = (_m.universe, _m.right, _m)
TEAM_OF = {cid: team for team, (_, ids, _m) in LINEUPS.items() for cid in ids}


def team_label(raw):
    """Team names are stored in capitals. Show them the way they are written."""
    if not raw or not raw.isupper():
        return raw or ""
    small = {"OF"}
    known = {"FUG": "FUG", "JAHADS": "Jahad's"}
    words = raw.split()
    return " ".join(
        known.get(w) or (w.lower() if i and w in small else w.capitalize())
        for i, w in enumerate(words)
    )
