"""Builds the site's data and, for private use, its pictures.

    python web/tools/build.py            write data.js from the sources
    python web/tools/build.py --art      also fetch pictures into web/private/ (never published)

web/private/ and web/.cache/ are ignored by git. Without web/private/ the site draws a
lettered panel for every character, so a published copy contains nobody's artwork.

Sources: superhero-api (MIT), TVmaze (CC BY-SA), Bangumi (CC BY-SA, through its API), dragonball-api.com,
demonslayer-api.com and individual Wikipedia articles. --art needs what cutout.py needs, and Pillow.
"""
import io, json, re, sys, threading, time, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]
CACHE, PRIVATE = WEB / ".cache", WEB / "private"
UA = {"User-Agent": "character-portal/1.0 (private, non-commercial)"}
STATS = ("int", "str", "spd", "dur", "pow", "com")

# The comics database files some heroes under an alias instead of a publisher.
DC_IDS = {63, 68, 71, 334, 340, 265, 266, 267, 491, 505, 454, 546, 549, 561, 562, 563, 613, 644}
OTHER = {"Dark Horse Comics", "NBC - Heroes", "Wildstorm", "Icon Comics", "SyFy", "", "George Lucas",
         "South Park", None, "ABC Studios", "Universal Studios", "Star Trek", "IDW Publishing", "Shueisha",
         "Sony Pictures", "J. K. Rowling", "Titan Books", "Rebellion", "Image Comics", "Microsoft",
         "J. R. R. Tolkien"}

WIKI = {1004: "Hal Jordan", 1011: "Dan Garret", 1018: "El Diablo (character)", 1019: "Captain Boomerang",
        1020: "Katana (DC Comics)", 2007: "Ma'alefa'ak", 2008: "Psimon", 2009: "Jinx (DC Comics)",
        2010: "Mammoth (comics)", 2011: "Gizmo (DC Comics)", 2012: "Shimmer (comics)",
        1029: "Power Man (Victor Alvarez)", 2017: "Corvus Glaive", 2022: "Scream (character)",
        2023: "Mania (character)", 1047: "Byakuya Kuchiki", 1051: "Tōshirō Hitsugaya",
        1052: "Kenpachi Zaraki", 1053: "Mayuri Kurotsuchi"}
SHOWS = {"Demon Slayer": ["Demon Slayer"], "Bleach": ["Bleach"], "One Piece": ["One Piece"],
         "Naruto": ["Naruto: Shippuden", "Naruto"], "Dragon Ball": ["Dragon Ball Super", "Dragon Ball Z"],
         "Fullmetal Alchemist": ["Fullmetal Alchemist: Brotherhood"], "Hellsing": ["Hellsing Ultimate"], "Ranma ½": ["Ranma 1/2"]}


def key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def tier(v):
    """One rule for everybody: how much force a character can bring, in seven steps."""
    force = .35 * v[4] + .25 * v[1] + .2 * v[3] + .2 * v[2]
    return 1 + sum(force >= step for step in (20, 35, 50, 65, 80, 92))


def load(name):
    return json.loads((CACHE / name).read_text())


def clean(s, limit=170):
    s = re.sub(r"\s+", " ", (s or "").strip())
    if s in ("-", "", "None", "null", "No alter egos found."):
        return None
    if len(s) > limit:
        s = re.split(r"[;,]\s*(?=[^;,]*$)", s[:limit])[0].rstrip(" ,;(") + "…"
    return s


def comics(heroes, original):
    wanted = {}
    for c in original:
        if c["universe"] not in ("marvel", "dc"):
            continue
        forced = {1008: 564, 1031: 667, 1026: 313, 1005: 265, 1013: 384, 1014: 641, 2002: 174, 2019: 687,
                  1032: 496, 2021: 671}.get(c["id"])
        hits = [h for h in heroes if h["id"] == forced] or [
            h for h in heroes if key(h["name"]) == key(c["title"])
            and ("DC" in (h["biography"]["publisher"] or "") or h["id"] in DC_IDS) == (c["universe"] == "dc")]
        if len(hits) > 1:
            hits = [h for h in hits if key(c["name"]).split("-")[-1] in key(h["biography"]["fullName"])] or hits
        if hits:
            wanted[hits[0]["id"]] = c["id"]
    count = {}
    rows = []
    for h in heroes:
        pub = h["biography"]["publisher"]
        if pub in OTHER:
            continue
        uni = "dc" if pub in ("DC Comics",) or h["id"] in DC_IDS else "marvel"
        b, a, w = h["biography"], h["appearance"], h["work"]
        img = h["images"]["lg"]
        rows.append(dict(
            name=h["name"], u=uni, real=clean(b["fullName"], 60), v=[h["powerstats"][k] for k in
            ("intelligence", "strength", "speed", "durability", "power", "combat")],
            side={"good": "h", "bad": "v"}.get(b["alignment"], "n"), src=1, orig=wanted.get(h["id"]),
            first=clean(b["firstAppearance"], 90), race=clean(a["race"], 40),
            height=clean((a["height"] or ["-"])[-1]), weight=clean((a["weight"] or ["-"])[-1]),
            job=clean(w["occupation"]), base=clean(w["base"], 110), group=clean(h["connections"]["groupAffiliation"]),
            aka=[x for x in b["aliases"] if clean(x)][:4],
            _img=None if "no-portrait" in img else img, _from="superhero-api",
            _page="https://github.com/akabab/superhero-api"))
        count[h["name"]] = count.get(h["name"], 0) + 1
    for r in rows:  # two Batmen need telling apart
        for f in ("height", "weight"):
            if r[f] and r[f].startswith("0 "):
                r[f] = None
        numbered = re.match(r"(.+) (?:II|III|IV|V|VI)$", r["name"])
        if r["real"] and (numbered or (count[r["name"]] > 1 and not r["orig"])):
            r["name"] = f"{numbered[1] if numbered else r['name']} ({r['real']})"
    return rows


def roster(heroes, tv, fan, wiki):
    by_id = {h["id"]: h for h in heroes}
    demon = {key(x["name"]): x["img"] for x in fan["ds"]["content"]}
    ball = {key(x["name"]): x for x in fan["db"]["items"]}
    rows = []
    uni = series = year = None
    for line in (WEB / "tools" / "roster.txt").read_text().splitlines():
        if line.startswith("@"):
            uni, series, year = (x.strip() for x in line[1:].split("|"))
            continue
        if not line.strip() or line.startswith("# "):
            continue
        name, other, stats, side, known = line.split("|")
        orig = None
        if name.startswith("#"):
            tag, name = name.split(" ", 1)
            orig = int(tag[1:])
        published = re.match(r"=(\d+)", stats)
        if published:
            p = by_id[int(published[1])]["powerstats"]
            v = [p[k] for k in ("intelligence", "strength", "speed", "durability", "power", "combat")]
        else:
            v = [int(x) for x in stats.split()]
        assert len(v) == 6 and all(0 <= x <= 100 for x in v), line
        show = series if series not in ("More anime", "") else None
        m = re.search(r", from (.+)$", known)
        if m:
            show, known = m[1], known[:m.start()]
        if other.startswith("%") and other != "%tv":
            m2 = other[1:]
            if uni in ("dc", "marvel"):
                show = None
            places = [m2]
        else:
            places = SHOWS.get(show, [show]) if show else list(tv)
        first = known[0].upper() + known[1:]
        r = dict(name=name, u=uni, v=v, side=side, src=1 if published else 0, orig=orig, known=first,
                 series=show, year=int(year) if year else None, _img=None)
        look = key(other) if other and other[0] not in "%@*" else key(name)
        page = WIKI.get(orig) or (other[1:] if other.startswith("*") else None)
        if page:
            r.update(_img=wiki[page]["img"], _from="Wikipedia",
                     _page="https://en.wikipedia.org/wiki/" + urllib.parse.quote(wiki[page]["page"]))
        elif show == "Demon Slayer" and look in demon:
            r.update(_img=demon[look], _from="Demon Slayer API", _page="https://www.demonslayer-api.com/")
        elif show == "Dragon Ball" and look in ball and other != "%tv":
            r.update(_img=ball[look]["image"], _from="Dragon Ball API", _page="https://dragonball-api.com/",
                     race=ball[look]["race"] if ball[look]["race"] != "Unknown" else None)
        else:
            for place in places:
                hit = next((c for c in (tv.get(place) or {"chars": []})["chars"] if c["img"] and key(c["name"]) == look), None)
                if hit:
                    r.update(_img=hit["img"], _from="TVmaze", _page=hit["url"])
                    break
        rows.append(r)
    return rows


LOCKS, LAST = {}, {}
GAP = {"api.bgm.tv": .25, "upload.wikimedia.org": 2.0, "static.tvmaze.com": .12, "cdn.jsdelivr.net": .03}


def fetch(url):
    """One polite request at a time per site, backing off when asked to."""
    host = urllib.parse.urlparse(url).netloc
    lock = LOCKS.setdefault(host, threading.Lock())
    for attempt in range(4):
        with lock:
            time.sleep(max(0, LAST.get(host, 0) + GAP.get(host, .4) - time.time()))
            LAST[host] = time.time()
        try:
            parts = urllib.parse.urlsplit(url)
            url = urllib.parse.urlunsplit(parts._replace(path=urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/@")))
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("still rate limited: " + url)


def picture(row):
    """Saves a large picture and a thumbnail, and returns what the site needs to frame them."""
    from PIL import Image
    full, thumb = PRIVATE / "art" / (row["id"] + ".webp"), PRIVATE / "art" / (row["id"] + ".s.webp")
    tag = CACHE / "done" / (row["id"] + ".txt")
    how = row.get("_how", [])
    made = " ".join([row["_img"], *how])
    if not full.exists() or (tag.read_text() if tag.exists() else "") != made:
        raw = CACHE / "raw" / re.sub(r"\W+", "-", row["_img"].split("//")[1])
        if not raw.exists():
            raw.write_bytes(fetch(row["_img"]))
        im = Image.open(raw)
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        if len(how) == 4:
            im = im.crop(tuple(map(int, how)))
        elif im.size in ((225, 350), (225, 349), (360, 460)):  # these come with a thin frame drawn on
            im = im.crop((6, 6, im.width - 6, im.height - 6))
        im.thumbnail((1200, 1400), Image.LANCZOS)
        if im.mode == "RGBA" and im.getchannel("A").getextrema()[0] > 250:
            im = im.convert("RGB")
        if im.mode == "RGB" and how != ["whole"] and row["_from"] not in ("superhero-api", "Wikipedia"):
            from cutout import lift
            im = lift(im, how) or im
        elif im.mode == "RGBA":
            im = im.crop(im.getchannel("A").getbbox())
        im.save(full, quality=86)
        small = im.copy()
        small.thumbnail((460, 620), Image.LANCZOS)
        small.save(thumb, quality=80)
        tag.write_text(made)
    with Image.open(full) as im:
        return dict(cut=int(im.mode == "RGBA"), w=im.width, h=im.height, by=row["_from"], page=row["_page"])


def main():
    heroes, original = load("heroes.json"), load("original.json")
    original = original if isinstance(original, list) else list(original.values())
    rows = roster(heroes, load("tvmaze.json"), load("fanapi.json"), load("wp.json"))
    rows = comics(heroes, original) + rows
    seen = {}
    for r in rows:
        k = key(r["name"])
        if k in seen:
            k = f"{k}-{key(r.get('series') or r['u'])}"
        assert k not in seen, k
        seen[k] = 1
        r["id"] = k
    better = {}
    for line in (WEB / "tools" / "bangumi.txt").read_text().splitlines():
        if line[0] != "#":
            who, number, *how = line.split()
            better[who] = dict(_how=how) if number == "-" else dict(
                _img=f"https://api.bgm.tv/v0/characters/{number}/image?type=large", _from="Bangumi",
                _page=f"https://bgm.tv/character/{number}", _how=how)
    assert set(better) <= set(seen), set(better) - set(seen)
    for r in rows:
        r.update(better.get(r["id"], {}))
    have = {r["orig"]: r["id"] for r in rows if r.get("orig")}
    lost = [c["title"] for c in original if c["id"] not in have]
    print(len(rows), "characters;", "originals not placed:", lost or "none")
    print("no picture:", ", ".join(r["name"] for r in rows if not r.get("_img")))
    for r in rows:
        r["tier"] = tier(r["v"])
    public = [{k: v for k, v in r.items() if k[0] != "_" and v not in (None, [], "")} for r in rows]
    (WEB / "data.js").write_text("/* Written by tools/build.py */\nwindow.CHARACTERS = [\n" + ",\n".join(
        json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in public) + "\n];\n")
    if "--art" not in sys.argv:
        return
    for folder in (PRIVATE / "art", CACHE / "raw", CACHE / "done"):
        folder.mkdir(parents=True, exist_ok=True)
    art, failed = {}, []

    def one(r):
        try:
            art[r["id"]] = picture(r)
        except Exception as e:
            failed.append(f"{r['id']}: {str(e)[:80]}")
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, [r for r in rows if r.get("_img")]))
    (PRIVATE / "art.js").write_text("window.ART = " + json.dumps(dict(sorted(art.items())), ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(len(art), "pictures;", len(failed), "failed:", failed[:12])


if __name__ == "__main__":
    main()
