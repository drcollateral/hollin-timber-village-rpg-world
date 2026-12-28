"""Everything alive in the country round about: what lives where, how many of each, what they eat, and what becomes of them.

Nothing here is written for one place or one animal. A region gets the kinds whose ground, water and climate it has and whose food is there (kinds.bin, and
whatever has been written for that country). What grows and what swarms rises and falls with rain, season and warmth; the animals follow it, share themselves out
over the grounds of the region, breed in their months, are frightened off, and are fewer for every one that is taken."""
import json
import math
import re
import zlib
from functools import cache
from pathlib import Path

from . import land, rules

J = json.loads
MILES = 30                   # how far a region reaches from where it was first come into
SCHEMA = """CREATE TABLE IF NOT EXISTS living(place TEXT, kind TEXT, n REAL, eggs REAL DEFAULT 0, young REAL DEFAULT 0, laid REAL DEFAULT 0, fed REAL DEFAULT .65, fear REAL DEFAULT 0, PRIMARY KEY(place,kind))"""
SEA = re.compile(r"\b(sea|coast|harbou?r|beach|tides?|surf|cliffs?)\b")
SALT = re.compile(r"\b(salt|brine|saline)\b|\bsaltern")
WORDS = dict(sand=re.compile(r"\b(sands?|dunes?|desert)\b"), reeds=re.compile(r"\b(reeds?|marsh|swamp|fen)\b"), fresh=re.compile(r"\b(river|stream|lake|beck|pond|spring|brook)s?\b"), farm=re.compile(r"\b(fields?|farms?|orchards?|barley|plough|paddocks?|crops?)\b"))
HOT = re.compile(r"\b(palms?|desert|cactus|dates|agave|mangroves?|jungle|monsoon|heat|camels?|llamas?|olives?|vines?|rice|cotton|parched|scorch\w*|adobe)\b")
COLD = re.compile(r"\b(snow|ice|icy|frost|frozen|fjords?|tundra|glaciers?|reindeer|sledges?)\b")
WARMER = dict(cold=-7, mild=0, hot=10)
WETLAND = {"fresh", "brine", "shore", "bog", "reeds"}
FULL = {1: 8, 2: 5, 3: 6, 4: 3}      # how many of a kind that goes alone a good piece of ground holds
PREY = {"small", "large"}
BIRDLIKE = .35                       # how much of itself a kind moves in a day towards better ground: what flies, and what walks
WALKS = .06


@cache
def _list():
    """The kinds. They are packed so that nobody who plays comes across them by accident."""
    f = Path(__file__).parent / "kinds.bin"
    return {k["id"]: k for k in J(zlib.decompress(f.read_bytes()))} if f.exists() else {}


# ------------------------------------------------------------ the ground
def text(p):
    return f"{p['name']} {p['description']}".lower()


def region(w, pid=None):
    """The region a place is in: whichever was first come into within thirty miles of it. A new one is made the first time anybody is there."""
    pid = pid or w.here
    p, R = w.place(pid), w.get("regions", {})
    near = sorted((d, k) for k, x in R.items() if (d := math.dist((p["x"], p["y"]), x["at"])) <= MILES)
    return near[0][1] if near else _found(w, p)


def grounds(w, rid):
    """Every piece of open ground in a region."""
    R = w.get("regions", {})
    x, y = R[rid]["at"]
    rows = w.all("SELECT * FROM places WHERE indoor=0 AND (x-?)*(x-?)+(y-?)*(y-?)<=? ORDER BY id", x, x, y, y, MILES ** 2)
    others = [r["at"] for k, r in R.items() if k != rid]
    return [w.place(p["id"]) for p in rows if not any(math.dist((p["x"], p["y"]), o) < math.dist((p["x"], p["y"]), (x, y)) for o in others)]


def _found(w, p):
    """Settle what country this is, once: its climate, its waters, and what lives in it."""
    near = [w.place(r["id"]) for r in w.all("SELECT id FROM places WHERE (x-?)*(x-?)+(y-?)*(y-?)<=? ORDER BY id", p["x"], p["x"], p["y"], p["y"], MILES ** 2)]
    said = " ".join(text(q) for q in near) + " " + " ".join(r["text"].lower() for r in w.all("SELECT text FROM area_lore WHERE place_id IN (SELECT value FROM json_each(?))", json.dumps([q["id"] for q in near])))
    hot, cold = len(HOT.findall(said)), len(COLD.findall(said))
    climate = "hot" if hot >= 3 and hot > 1.5 * cold else "cold" if cold >= 6 and cold > 3 * hot else "mild"
    rid = p["id"]
    w.set("regions", {**w.get("regions", {}), rid: dict(at=[p["x"], p["y"]], climate=climate, salt=sum(bool(SALT.search(text(q))) for q in near) >= 2, day=rules.day(w.minute), toll={})})
    _waters(w, rid)
    _cast(w, rid)
    _settle(w, rid)
    return rid


def water(w, p):
    """('brine', 'fresh' or '', how much of it now: 0 to 3)"""
    own = w.get("waters", {}).get(p["id"])
    n = land.standing(w, p)
    if own:
        return ("brine" if own["salt"] else "fresh"), n
    if "water" in p["tags"]:
        return ("brine" if SALT.search(text(p)) and not SEA.search(text(p)) else "fresh"), max(2, n)
    return (("brine" if SALT.search(text(p)) and "low" in p["tags"] else "fresh"), n) if n else ("", 0)


def lands(w, p, ever=False):
    """What kinds of ground this is, for whoever might live on it. ever: with the water it has only at times."""
    t, own = text(p), w.get("waters", {}).get(p["id"])
    out = {x for x in p["tags"] if x in ("open", "forest", "dark", "rock", "high", "low", "bog")} | {k for k, rx in WORDS.items() if k != "fresh" and rx.search(t)}
    if p["indoor"]:
        return {"houses"}
    if p["kind"] in ("hamlet", "village", "town"):
        out |= {"farm", "houses"}
    if SEA.search(t):
        out.add("shore")
    kind, n = water(w, p)
    if n >= 2 or own and own["lasting"]:
        out.add(kind)
        if own and own["salt"] is False or "bog" in out:
            out.add("reeds")
    elif ever and ("low" in out or own):
        out.add("brine" if own and own["salt"] or SALT.search(t) else "fresh")
    return out or {"open"}


# ------------------------------------------------------------ waters
HOW = dict(brine=(("lagoon", "a sheet of shallow salt water with crusted edges"), ("salt pool", "a pool of still brine in a white hollow"), ("salt lake", "a wide shallow lake, bitter to taste, with bare shores")),
           fresh=(("spring", "a spring that wells up among stones and runs a little way before the ground takes it"), ("pool", "a pool with green banks, and hoof marks all round it"), ("mere", "a quiet water with rushes along one side")))
CALLED = ("Long", "Blind", "White", "Far", "Little", "Broken", "Crooked", "Lower", "Cold", "Old", "Split", "Grey", "Round", "Still")
SHINE = "a way over open ground, with a gleam of water far off to the {}"


def _waters(w, rid):
    """A region has several waters, some that last and some that come and go. Where the map has too few, they are laid out once, at real distances from everything."""
    R = w.get("regions", {})[rid]
    here, r = grounds(w, rid), rules.rng(w, "waters", rid)
    have = [p for p in here if {"water", "bog"} & set(p["tags"])]
    want = max(0, r.choice((4, 5, 5, 6)) - len(have))
    if len(here) < 3 or not want:
        return
    spots, names, new = [(p["x"], p["y"]) for p in here], set(), {}
    for i in range(want):
        for _ in range(60):
            turn, far = r.random() * 2 * math.pi, r.uniform(3, 22)
            x, y = R["at"][0] + far * math.cos(turn), R["at"][1] + far * math.sin(turn)
            if min(math.dist((x, y), s) for s in spots) >= 2.5:
                break
        else:
            continue
        spots.append((x, y))
        salt = bool(R["salt"] and i % 4 != 1)  # there is sweet water somewhere, or nobody would live there
        lasting = i < 2 + (want > 4)
        noun, said = r.choice(HOW["brine" if salt else "fresh"])
        name = next(n for n in (f"{r.choice(CALLED)} {noun.title()}" for _ in range(99)) if n not in names)
        names.add(name)
        pid = f"{rid}_w{i}"
        size = round(r.choice((.5, .8, 1, 1.5, 2)), 1)
        new[pid] = dict(lasting=lasting, salt=salt, size=size)
        by = sorted((p for p in here if p["kind"] != "ruin"), key=lambda p: (math.dist((x, y), (p["x"], p["y"])), p["id"]))[:2]
        w.x("INSERT INTO places(id,name,kind,x,y,vx,vy,known,visited,indoor,tags,description,details) VALUES(?,?,'country',?,?,NULL,NULL,0,0,0,?,?,'[]')", pid, name, round(x, 2), round(y, 2),
            json.dumps(["open", "water"] if lasting else ["open", "low"]), (said if lasting else f"A hollow where water gathers: when there is any, {said}")[0].upper() + (said if lasting else f"A hollow where water gathers: when there is any, {said}")[1:] + ".")
        for p in by:
            d = math.dist((x, y), (p["x"], p["y"]))
            w.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES(?,?,?,'path',0,?,?,?)", p["id"], pid, max(15, round(d * 22)), 12 if p["visited"] else 0,
                SHINE.format(_compass(p["x"], p["y"], x, y)), f"back towards {p['name']}" if p["known"] else f"a way off to the {_compass(x, y, p['x'], p['y'])}")
    w.set("waters", {**w.get("waters", {}), **new})


def _compass(x, y, x2, y2):
    a = math.degrees(math.atan2(y2 - y, x2 - x)) % 360
    return ("east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east")[int((a + 22.5) // 45) % 8]


# ------------------------------------------------------------ what lives there
@cache
def last(name):
    return re.split(r" of |,|\(", name.lower())[0].split()[-1].rstrip("s")


GENERIC = dict(eats=["grass", "seeds"], is_food=["small"], flock_low=1, flock_high=2, months=[], breeds=[4, 5, 6], nest="ground", young=4, rare=2, seen=[], heard="", trace="", people="", belief="", looks="", climates=["cold", "mild", "hot"], group="beast")


def nature(b):
    """How an animal lives. One written for some country by name lives as the kind it is named for does; one that is like nothing known, by its size and where it is found."""
    if b["id"].split("@")[0] in _list():
        return _list()[b["id"].split("@")[0]]
    like = next((k for k in _list().values() if last(k["name"]) == last(b["name"])), None)
    bird, wet = land.bird(b["name"], b["hide"]), land.wants(b) == "water"
    own = dict(like) if like else {**GENERIC, "group": "bird" if bird else "beast"}
    if not like:
        if wet:
            own.update(eats=["swimmers", "algae", "flies", "fish"][:4 if b["size"] < 3 else 2], flock_high=12 if bird else 2)
        elif b["fierce"] or b["size"] == 2 and not bird:
            own.update(eats=["small", "carrion", "eggs"], young=3)
        elif bird:
            own.update(eats=["seeds", "flies", "grass"], flock_high=5, young=5)
        if b["size"] >= 3:
            own.update(is_food=["large"], young=1, flock_high=max(own["flock_high"], 3))
        if land.wants(b) == "cover":
            own["eats"] = [*own["eats"], "leaves", "litter"]
    return {**own, "name": b["name"], "size": b["size"], "lands": _grounds_of(b)}


def _grounds_of(b):
    """The country an animal was written down for, in the words used here. One that wants water will have salt water or fresh."""
    t = set(J(b["tags"]))
    return sorted((t & {"open", "forest", "dark", "rock", "high", "low", "bog"}) | ({"brine", "fresh", "reeds"} if "water" in t or land.wants(b) == "water" else set()))


GROWS = dict(open=("grass", "seeds", "litter", "nectar"), forest=("leaves", "seeds", "fruit", "litter", "nectar"), dark=("leaves", "litter"), rock=("grass", "seeds", "litter"), high=("grass", "seeds", "litter"), low=("grass", "litter", "seeds"),
             bog=("grass", "litter", "algae", "leaves"), fresh=("algae", "litter"), brine=("algae",), shore=("algae", "litter"), sand=("seeds", "litter", "grass"), reeds=("grass", "litter", "seeds"), farm=("stores", "seeds", "grass", "litter", "fruit"), houses=("stores", "litter"))


def _cast(w, rid):
    """Which kinds live in a region. It must have the ground and the climate for them, and in the end something for each of them to eat."""
    R = w.get("regions", {})[rid]
    here = grounds(w, rid)
    ground = {x for p in here for x in lands(w, p, True)}
    has = {last(b["name"]) for b in w.all("SELECT * FROM beasts") if not b["area"] or b["area"] in {p["id"] for p in here}}
    kept = {k["id"]: k for k in _list().values() if set(k["lands"]) & ground and R["climate"] in k["climates"] and last(k["name"]) not in has
            and rules.rng(w, "lives here", rid, k["id"]).random() < {1: .95, 2: .7, 3: .4}[k["rare"]]}
    while True:
        food = {f for x in ground for f in GROWS[x]} | {f for k in kept.values() for f in k["is_food"]} | ({"carrion"} if any(k["size"] for k in kept.values()) else set()) | ({"eggs"} if any(k["group"] == "bird" for k in kept.values()) else set())
        gone = [i for i, k in kept.items() if not set(k["eats"]) & food]
        if not gone:
            break
        for i in gone:
            del kept[i]
    known = {b["name"] for b in w.all("SELECT name FROM beasts WHERE known=1")}
    w.set("regions", {**w.get("regions", {}), rid: {**R, "cast": sorted(kept)}})
    for i, k in kept.items():
        if k["size"]:  # the ones that can be hunted, butchered and plucked are rows with all the others
            tags = sorted({dict(fresh="water", brine="water", shore="water", reeds="bog", sand="open", farm="open", houses="open").get(x, x) for x in k["lands"]})
            w.x("INSERT OR IGNORE INTO beasts VALUES(?,?,?,?,?,?,?,?,?,?,?)", f"{i}@{rid}", k["name"], k["size"], json.dumps(tags), k["wary"], k["fierce"], k["meals"], k["skin"], json.dumps([k["from_hour"], k["to_hour"]]), int(k["name"] in known), rid)


def beasts(w, rid):
    """{id: the row} of every animal of the region that is big enough to count one by one."""
    here = {p["id"] for p in grounds(w, rid)}
    return {b["id"]: b for b in w.all("SELECT * FROM beasts ORDER BY id") if b["area"] == rid or "@" not in b["id"] and (not b["area"] or b["area"] in here)}


# ------------------------------------------------------------ what grows and swarms
def _soon(old, target, up, down=None):
    return round(old + (target - old) * (up if target > old else down if down is not None else up), 3)


def feed(w, R, p, f):
    """One day of what there is to eat on a piece of ground, 0 to 1. What swims needs some days of water before it is hatched and grown, and is gone soon after the water is."""
    month = rules.date(w, w.minute)[0]
    warm = max(0, min(1, (rules.MEAN_TEMP[month] + WARMER[R["climate"]] + 2) / 20))
    kind, n = water(w, p)
    own = w.get("waters", {}).get(p["id"], {})
    lasts = own.get("lasting") or "water" in p["tags"]
    days = min(60, f.get("days", 0) + 1) if n >= 2 else max(0, f.get("days", 0) - (12 if not n else 2))
    hot, summer, autumn = R["climate"] == "hot", 3 <= month <= 8, 6 <= month <= 10
    damp = min(1, .15 + w.get("wet", 0) / 25)
    want = dict(algae=((0, .35, .8, .65)[n]) * (.35 + .65 * warm), flies=min(1, warm * (.35 + .25 * min(2, n))), worms=.75 if damp > .4 or lasts else .2, fish=.75 if lasts and kind == "fresh" else 0,
                grass=damp * (.2 + .8 * warm), seeds=.85 if autumn or hot and damp > .3 else .45, leaves=.9 if summer else .5 if hot else .2, fruit=.8 if autumn else .25 if hot else .05, litter=.6, nectar=.7 if summer else .15, stores=.6, carrion=.4, eggs=.6 if 2 <= month <= 6 else .05)
    want["swimmers"] = min(1, f.get("algae", want["algae"]) * 1.15) if days >= 3 else 0
    speed = dict(algae=(.3, .6), swimmers=(.25, .7), flies=(.2, .2), worms=(.3, .1), grass=(.07, .04))
    out = {k: _soon(f.get(k, v), v, *speed.get(k, (.1, .1))) for k, v in want.items()}
    out["small"] = _soon(f.get("small", .5), min(1, .2 + .4 * out["seeds"] + .3 * out["flies"]), .05)
    grows = {x for l in lands(w, p, True) for x in GROWS[l]}
    return {**{k: v for k, v in out.items() if k in grows or k in ("flies", "worms", "small", "swimmers", "fish", "carrion", "eggs")}, "days": days}


def _food(k, f, large):
    """How well one kind can feed where there is this much of everything."""
    have = sorted(((large if x == "large" else f.get(x, 0)) * (.25 if wades(k) and x not in WET_FOOD else 1) for x in k["eats"]), reverse=True)
    return .8 * have[0] + .2 * (have[1] if len(have) > 1 else have[0]) if have else 0


WET_FOOD = {"algae", "swimmers", "fish"}


def wades(k):
    """Whether it lives by what is in water. On dry ground there are only a few of them, passing over."""
    return bool(WETLAND & set(k["lands"]) and WET_FOOD & set(k["eats"][:2]))


def full(k, own=None):
    """How many of a kind one good piece of ground holds when nothing is wrong."""
    n = k["flock_high"] * 1.2 if k["flock_high"] > 4 else FULL.get(max(1, k["size"]), 6)
    return n * (.5 if set(k["eats"]) <= {"small", "large", "carrion", "eggs", "fish"} and k["flock_high"] <= 4 else 1) / (1 + .4 * (k["rare"] - 1)) * (own or {}).get("size", 1)


def in_season(k, month):
    return not k["months"] or month in k["months"]


# ------------------------------------------------------------ day by day
def _state(w, rid):
    here = grounds(w, rid)
    ids = json.dumps([p["id"] for p in here] + ["@" + rid])
    rows = {(r["place"], r["kind"]): dict(r) for r in w.all("SELECT * FROM living WHERE place IN (SELECT value FROM json_each(?))", ids)}
    return here, rows


def _keep(w, rows):
    w.con.executemany("INSERT OR REPLACE INTO living(place,kind,n,eggs,young,laid,fed,fear) VALUES(?,?,?,?,?,?,?,?)", [(p, k, *(round(r[x], 3) for x in ("n", "eggs", "young", "laid", "fed", "fear"))) for (p, k), r in rows.items()])


def _row():
    return dict(n=0, eggs=0, young=0, laid=0, fed=.65, fear=0)


def _settle(w, rid, only=None):
    """How things stand on the first day: the animals are where they would be by now, and what the season keeps away is away."""
    feeds = w.get("feeds", {})
    R = w.get("regions", {})[rid]
    here = only or grounds(w, rid)
    for p in here:
        f = {}
        for _ in range(12):
            f = feed(w, R, p, f)
        feeds[p["id"]] = f
    w.set("feeds", feeds)
    _day(w, rid, first=True, only=only)


def _day(w, rid, first=False, only=None):
    """One day in the life of a region."""
    R, feeds, waters = w.get("regions", {})[rid], w.get("feeds", {}), w.get("waters", {})
    here, rows = _state(w, rid)
    here = only or here
    month = rules.date(w, w.minute)[0] + 1
    B = beasts(w, rid)
    K = {i: nature(b) for i, b in B.items()}
    for p in here:
        if not first or p["id"] not in feeds:
            feeds[p["id"]] = feed(w, R, p, feeds.get(p["id"], {}))
    ground = {p["id"]: lands(w, p) for p in here}
    total = lambda i: sum(rows.get((p["id"], i), {"n": 0})["n"] for p in here)
    prey = {}  # how much of the big game there is, against what there might be
    for i, k in K.items():
        if "large" in k["is_food"]:
            a, z = prey.get("large", (0, 0))
            prey["large"] = (a + total(i), z + full(k) * max(1, sum(bool(ground[p["id"]] & set(k["lands"])) for p in here)) * .5)
    large = 1 if first or "large" not in prey else min(1, .15 + prey["large"][0] / max(1, prey["large"][1]))
    ice = rules.temperature(w, w.minute, w.get("weather")) + WARMER[R["climate"]] < -4
    for i, k in K.items():
        flies = k["group"] == "bird"
        room, f = {}, {}
        for p in here:
            x, r = p["id"], rows.get((p["id"], i))
            fits = bool(ground[x] & set(k["lands"])) and in_season(k, month) and not (ice and set(k["eats"]) <= {"algae", "swimmers", "flies", "worms"})
            f[x] = _food(k, feeds[x], large) if fits else 0
            if fits and wades(k) and not ground[x] & WETLAND:
                f[x] *= .3
            taste = rules.rng(w, "likes it here", x, i, rules.day(w.minute) // 6).uniform(.45, 1.55)  # for reasons of its own
            room[x] = taste * full(k, waters.get(x)) * f[x] ** 1.3 * (1 - .9 * min(1, (r or _row())["fear"] / 5)) if fits else 0
        C, away = sum(room.values()), rows.setdefault(("@" + rid, i), _row())
        if first:
            typical = full(k) * .7 * max(1, min(6, sum(bool(lands(w, p, True) & set(k["lands"])) for p in here)))
            for x, n in room.items():
                if n > .05:
                    rows[(x, i)] = {**_row(), "n": n * .8, "fed": f[x]}
            if only:
                continue
            away["n"] = max(0, typical * .8 - C * .8)
            continue
        mine = {x: rows.get((x, i)) or _row() for x in room}
        N = sum(r["n"] for r in mine.values())
        # more than the ground can feed: birds go elsewhere, and the rest die; more ground than there are to feed on it: they come back
        if N > 1.1 * C and N > 0:
            lost = (N - 1.1 * C) * (.3 if flies else .03)
            for r in mine.values():
                r["n"] -= lost * r["n"] / N
            if flies or not in_season(k, month):
                away["n"] += lost
            N -= lost
        elif C > N and away["n"] > 0:
            back = min(away["n"], (C - N) * (.2 if flies else .05))
            away["n"] -= back
            for x, r in mine.items():
                r["n"] += back * room[x] / C
            N += back
        elif C > N and N < .3 * C and not k["months"]:  # a few come in from the next country
            for x, r in mine.items():
                r["n"] += .002 * room[x]
        move = BIRDLIKE if flies else WALKS
        for x, r in mine.items():
            if C > 0 and N > 0:
                r["n"] += (N * room[x] / C - r["n"]) * move
            r["n"] *= 1 - .0004 - (.004 if f[x] < .15 else 0)
            r["fed"] += (min(1, f[x]) - r["fed"]) * .08 if r["n"] > .01 else 0
            r["fear"] *= .82
        _breed(w, rid, k, i, mine, f, month, C, N, ground)
        for x, r in mine.items():
            if r["n"] > .01 or r["eggs"] > .01 or r["young"] > .01 or r["fear"] > .05 or (x, i) in rows:
                rows[(x, i)] = r
    if not first:
        _others_hunt(w, rid, here, rows, K, R)
    _keep(w, rows)
    w.set("feeds", feeds)
    w.set("regions", {**w.get("regions", {}), rid: {**R, "day": rules.day(w.minute)}})


def _breed(w, rid, k, i, mine, f, month, C, N, ground):
    """Eggs in the months for it, where there is food and peace. What nests in crowds does it in one place only, and with water round it."""
    if month not in (k["breeds"] or (4, 5, 6)):  # what makes no nest bears or spawns its young all the same
        for r in mine.values():
            r["eggs"], r["laid"] = r["eggs"] * .8, 0
    else:
        sat = []
        spots = [x for x, r in mine.items() if r["n"] >= 1.5 and f[x] >= .35 and r["fear"] < 3 and r["laid"] < 1e6]
        if k["nest"] in ("colony", "mound") or k["flock_high"] >= 40:
            sat = [x for x in spots if mine[x]["eggs"] >= 1]
            wet = [x for x in spots if not WETLAND & set(k["lands"]) or ground[x] & WETLAND]
            spots = sat[:1] or sorted(wet, key=lambda x: (-mine[x]["n"], x))[:1]
        for x in spots:
            r = mine[x]
            want = (N * .8 if sat or len(spots) == 1 and k["flock_high"] >= 40 else r["n"]) / 2 * max(1, min(k["young"], 12)) * min(1, .3 + f[x])
            if r["laid"] < want:
                new = min(want - r["laid"], want * .12)
                r["eggs"] += new
                r["laid"] += new
    space = max(0, min(1, (1.15 * C - N) / C)) if C > 0 else 0
    for r in mine.values():
        hatched, grown = r["eggs"] / 28, r["young"] / 60
        r["eggs"] -= hatched
        r["young"] += hatched * .8 - grown
        r["n"] += grown * .85 * max(.35, space)


TINTED = {"pink": re.compile(r"\b(flamingo|spoonbill)s?\b"), "scarlet": re.compile(r"\bscarlet\b")}  # coloured by the swimmers and the algae they eat


def tinted(b):
    return next((t for t, rx in TINTED.items() if b and rx.search(b["name"].lower())), "")


HUNTS = re.compile(r"hunt|trapp|poach|fowl|gamekeep|bird.?catch|catcher")


def _others_hunt(w, rid, here, rows, K, R):
    """Other people take their share, and so do the hunters among the animals. When a kind has been taken too hard, those who live by it notice."""
    toll = {i: t * .97 for i, t in R.get("toll", {}).items() if t > .05}
    ids = json.dumps([p["id"] for p in here])
    folk = [n for n in w.all("SELECT id,trade,home FROM npcs WHERE COALESCE(doing,'')<>'dead' AND home IN (SELECT id FROM places WHERE id IN (SELECT value FROM json_each(?)) OR indoor=1)", ids) if HUNTS.search(n["trade"].lower()) and w.place(n["home"]) and region_of(w, n["home"]) == rid]
    game = [i for i, k in K.items() if 1 <= k["size"] <= 3 and sum(rows.get((p["id"], i), {"n": 0})["n"] for p in here) >= 5]
    r = rules.rng(w, "others hunting", rid, rules.day(w.minute))
    for n in folk[:12]:
        if game and r.random() < .5:
            i = r.choices(game, [sum(rows.get((p["id"], g), {"n": 0})["n"] for p in here) for g in game])[0]
            spot = max((p["id"] for p in here), key=lambda x: rows.get((x, i), {"n": 0})["n"])
            rows[(spot, i)]["n"] = max(0, rows[(spot, i)]["n"] - 1)
    for i, k in K.items():
        if "small" in k["eats"] or "large" in k["eats"]:
            eaten = sum(rows.get((p["id"], i), {"n": 0})["n"] for p in here) * .004
            food = [(key, x) for key, x in rows.items() if key[0][0] != "@" and key[1] in K and x["n"] > 2 and set(K[key[1]]["is_food"]) & set(k["eats"]) & PREY and key[1] != i]
            tot = sum(x["n"] for _, x in food)
            for _, x in food:
                x["n"] -= min(x["n"] * .02, eaten * x["n"] / tot)
    said = R.get("said", {})
    for i, t in toll.items():
        left = sum(rows.get((p["id"], i), {"n": 0})["n"] for p in here)
        if i in K and t >= 6 and t > .35 * left and rules.day(w.minute) - said.get(i, -999) > 60 and folk:
            from . import social
            said = {**said, i: rules.day(w.minute)}
            social.add_fact(w, f"There are fewer of the {plural(K[i]['name'])} than there were. Somebody has been taking more than their share.", 1, [n["id"] for n in folk])
    R["toll"], R["said"] = toll, said


def region_of(w, pid):
    """The region a place is in, if anybody has yet been in it."""
    p = w.place(pid)
    near = sorted((d, k) for k, x in w.get("regions", {}).items() if p and (d := math.dist((p["x"], p["y"]), x["at"])) <= MILES)
    return near[0][1] if near else None


def plural(name):
    head, *rest = re.split(r"( of |,|\()", name, maxsplit=1)
    one = head.split()[-1]
    if one in ("sheep", "deer", "fish", "geese", "mice", "grouse", "teal", "snipe", "plover", "swine") or one.endswith(("fish", "deer", "grouse", "sheep")):
        return name
    many = {"goose": "geese", "mouse": "mice", "wolf": "wolves", "fox": "foxes", "louse": "lice", "ox": "oxen", "calf": "calves"}.get(one) or (
        one[:-5] + "mouse"[:0] + "mice" if one.endswith("mouse") else one[:-1] + "ies" if re.search(r"[^aeiou]y$", one) else one + "es" if re.search(r"(s|x|z|ch|sh)$", one) else one + "s")
    return head[:len(head) - len(one)] + many + "".join(rest)


def day(w):
    """The clock has come to a new day. Only the country the player is in goes on day by day; the others are caught up with when somebody comes there."""
    if w.get("dead"):
        return
    rid = region_of(w, w.here)
    if rid:
        _day(w, rid)


def arrive(w):
    """Coming into a region: it is made if it is new, and if nobody has been here for a while it is brought up to today."""
    rid = region(w)
    behind = rules.day(w.minute) - w.get("regions", {})[rid]["day"]
    for _ in range(min(30, behind)):
        _day(w, rid)
    new = [p for p in ([w.place(w.here)] if not w.place(w.here)["indoor"] else []) if p["id"] not in w.get("feeds", {})]
    if new:  # ground that was not on the map when the region was settled
        _settle(w, rid, new)
    return rid


# ------------------------------------------------------------ for the hunter
def of(w, place, i):
    return w.one("SELECT * FROM living WHERE place=? AND kind=?", place, i)


def game(w, p):
    """Every animal big enough to follow that belongs on ground like this, whether or not any are about."""
    rid = arrive(w)
    ground = lands(w, p, True)
    return [b for b in beasts(w, rid).values() if set(nature(b)["lands"]) & ground]


def numbers(w, p, b):
    """0 very sparse, 1 sparse, 2 some, 3 common: what there is on this ground today, against what there is at the best of times."""
    r, k = of(w, p["id"], b["id"]), nature(b)
    if not r:
        return 0
    x = r["n"] / full(k, w.get("waters", {}).get(p["id"]))
    return 0 if x < .1 or r["n"] < 1 else 1 if x < .3 else 2 if x < .6 else 3


def abroad(w, p, b):
    """Whether any of them are to be met with here today."""
    r, k = of(w, p["id"], b["id"]), nature(b)
    n, flock = r["n"] if r else 0, min(15, (k["flock_low"] + k["flock_high"]) / 2)
    return n >= .8 and (n >= .6 * full(k, w.get("waters", {}).get(p["id"])) or rules.rng(w, "abroad", p["id"], b["id"], rules.day(w.minute)).random() < 1 - math.exp(-.12 - 1.6 * n / flock))


def together(w, p, b):
    """How many are in one another's company here just now."""
    r, k = of(w, p["id"], b["id"]), nature(b)
    n = int(round(r["n"])) if r else 1
    lo, hi = min(k["flock_low"], max(1, n)), min(k["flock_high"], max(1, n))
    x = rules.rng(w, "together", p["id"], b["id"], rules.day(w.minute)).random()
    return max(1, round(lo * (hi / lo) ** x))


def taken(w, place, i, n=1):
    """Somebody has killed or caught some."""
    w.x("UPDATE living SET n=MAX(0,n-?) WHERE place=? AND kind=?", n, place, i)
    rid = region_of(w, place)
    if rid:
        R = w.get("regions", {})
        R[rid]["toll"] = {**R[rid].get("toll", {}), i: R[rid].get("toll", {}).get(i, 0) + n}
        w.set("regions", R)


def fear(w, place, i):
    r = of(w, place, i)
    return r["fear"] if r else 0


def disturb(w, place, i, flock, gone):
    """Animals that have been put up. They remember it for days, and those on eggs lose some; troubled enough, they give the nests up for the year. gone: they have left this ground."""
    rid, r = region_of(w, place), of(w, place, i)
    if not rid or not r:
        return
    k = nature(w.one("SELECT * FROM beasts WHERE id=?", i))
    r["fear"] += 1
    if r["eggs"] >= 1 and (k["nest"] in ("colony", "mound", "ground", "reeds") or flock > 5):
        r["eggs"] *= 1 - min(.6, .08 * r["fear"] + .04)
        if r["fear"] >= 4:
            r["eggs"], r["laid"] = 0, 1e9
            folk = [n["id"] for n in w.all("SELECT * FROM npcs WHERE COALESCE(doing,'')<>'dead'") if HUNTS.search(n["trade"].lower()) and region_of(w, n["home"]) == rid] if flock >= 10 else []
            if folk:
                from . import social
                social.add_fact(w, f"The {plural(k['name'])} have left their nests at {w.place(place)['name']}, eggs and all. Something, or somebody, would not leave them in peace.", 1, folk[:6])
    left = min(r["n"], flock) if gone else 0
    w.x("UPDATE living SET n=n-?,fear=?,eggs=?,laid=? WHERE place=? AND kind=?", left, round(r["fear"], 2), r["eggs"], r["laid"], place, i)
    w.x("UPDATE living SET fear=fear+.25 WHERE place=? AND kind<>? AND n>=1", place, i)  # the rest saw them go
    if left:
        others = [x for x in w.all("SELECT * FROM living WHERE kind=? AND place<>? AND place NOT LIKE '@%' AND n>0 ORDER BY n DESC", i, place) if region_of(w, x["place"]) == rid][:4]
        whole = sum(x["n"] for x in others)
        for x in others:
            w.x("UPDATE living SET n=n+? WHERE place=? AND kind=?", left * x["n"] / whole, x["place"], i)
        if not others:
            w.x("INSERT OR IGNORE INTO living(place,kind,n) VALUES(?,?,0)", "@" + rid, i)
            w.x("UPDATE living SET n=n+? WHERE place=? AND kind=?", left, "@" + rid, i)


# ------------------------------------------------------------ nests
NESTS = dict(ground="a scrape in the ground", mound="a crowd of low mud mounds, each with its hollow", colony="a crowd of nests, hardly a step apart", burrow="a burrow", cliff="a ledge of the rock", tree="a nest up a tree", den="a den", reeds="a nest woven among the reeds", water="a raft of weed on the water")
EGGY = {"egg", "eggs", "nest", "nests", "nesting", "chick", "chicks", "colony"}


def nesting(w, p):
    """[(the animal, how it lives, its row)] of what has eggs here that a person could find."""
    B = {b["id"]: b for b in game(w, p)}
    return [(B[r["kind"]], nature(B[r["kind"]]), r) for r in w.all("SELECT * FROM living WHERE place=? AND eggs>=1 ORDER BY kind", p["id"]) if r["kind"] in B and nature(B[r["kind"]])["group"] in ("bird", "reptile") and nature(B[r["kind"]])["nest"] != "none"]


def eggs(w, p, words, want, c):
    """Look for nests, and take eggs from them. The birds see it done."""
    from . import bodies, craft
    from .actions import into_hands, make_item
    c.pass_time(max(30, min(want, 180)))
    if c.seen.cut:
        return
    found = nesting(w, p)
    named = [x for x in found if words & set(re.findall(r"[a-z]+", x[0]["name"].lower()))]
    pool = named or found
    crowd = lambda x: x[2]["eggs"] >= 12 and x[1]["nest"] in ("colony", "mound")
    if not pool:
        c.roll("nests", "notice", 11, "Looking for nests")
        c.fact("You find no nest with anything in it.")
        return
    b, k, r = max(pool, key=lambda x: (crowd(x), x[2]["eggs"]))
    got = c.roll("nests", "notice", 6 if crowd((b, k, r)) else 11 + (k["nest"] in ("cliff", "tree")) * 2, "Looking for nests")
    if not got["ok"]:
        c.fact("You look for a good while and find no nest.")
        return
    name = b["name"] if b["known"] else "strange"
    n = max(1, min(int(r["eggs"]), 12 if crowd((b, k, r)) else max(1, min(k["young"], 8))))
    i = make_item(w, f"raw {name} egg{'s' if n > 1 else ''}", "food", ["food", "raw"], "place", w.here, "", notes=f"from {NESTS.get(k['nest'], 'a nest')}")
    w.x("UPDATE items SET qty=? WHERE id=?", n, i)
    bodies.grade(w, i, 2)
    w.x("UPDATE living SET eggs=eggs-? WHERE place=? AND kind=?", n, p["id"], b["id"])
    disturb(w, p["id"], b["id"], together(w, p, b), False)
    held = into_hands(w, w.one("SELECT * FROM items WHERE id=?", i), n)
    said = f"the {plural(b['name'])}" if b["known"] else k["looks"]
    c.fact(f"You find {NESTS.get(k['nest'], 'a nest')}: {said}. You take {n} egg{'s' if n > 1 else ''}{'' if held else ', and set them down, having no hand for them'}." + (" The birds are up and crying over you." if k["group"] == "bird" else ""))


# ------------------------------------------------------------ what anybody sees and hears
def _awake(k, h):
    a, z = k["from_hour"], k["to_hour"]
    return a == z or (a <= h < z if a < z else h >= a or h < z)


def about(w, known=False):
    """A few of the living things that are here to be seen or heard at this hour, in words. The same for the whole of the hour. known: name them all, for somebody who lives here."""
    p = w.place(w.here)
    rid = region_of(w, p["id"])
    if not rid or rid not in w.get("regions", {}):
        return []
    R, h, month = w.get("regions", {})[rid], rules.tod(w.minute) // 60, rules.date(w, w.minute)[0] + 1
    ground, f = lands(w, p), w.get("feeds", {}).get(p["id"], {})
    warm = rules.temperature(w, w.minute, w.get("weather")) + WARMER[R["climate"]]
    r = rules.rng(w, "about", p["id"], w.minute // 60)
    if p["indoor"] and r.random() < .55:
        return []
    seen = []
    names = set(w.get("creatures", []))
    for i in R.get("cast", []):
        k = _list().get(i)
        if not k or k["size"] or not ground & set(k["lands"]) or not _awake(k, h) or not in_season(k, month):
            continue
        if k["group"] in ("insect", "spider", "frog", "reptile", "snail") and warm < 9 or w.get("weather")["rain"] > 1 and k["group"] in ("insect", "bird", "reptile"):
            continue
        food = 1 if p["indoor"] else _food(k, {**dict(small=.5), **f}, .5)
        if food > .15:
            seen.append((k, None, food / k["rare"], known or i in names))
    if not p["indoor"] and p["kind"] not in ("town", "village"):
        for b in game(w, p):
            k = nature(b)
            if J(b["hours"]) and _hour(J(b["hours"]), h) and abroad(w, p, b) and k["seen"]:
                seen.append((k, together(w, p, b), 1.6 + .5 * numbers(w, p, b), known or bool(b["known"])))
    out = []
    for _ in range(min(len(seen), 1 if p["indoor"] else r.choice((2, 3, 3)))):
        x = r.choices(seen, [s[2] for s in seen])[0]
        seen.remove(x)
        out.append(_words(r, *x))
    return out


def _hour(hours, h):
    a, z = hours
    return a <= h < z if a < z else h >= a or h < z


def _words(r, k, n, _, known):
    n = n or max(1, round(k["flock_low"] * (max(1, min(k["flock_high"], 400)) / max(1, k["flock_low"])) ** r.random()))
    near = f"about {round(n, -1)}" if n >= 15 else "a few" if n > 2 else "two" if n == 2 else ""
    a = "an" if k["name"][0] in "aeiou" else "a"
    what = (f"{near} {plural(k['name'])}" if near else f"{a} {k['name']}") if known else (f"{near}, each {k['looks']}" if near and k["looks"] else k["looks"])
    way = r.random()
    if way < .15 and k["heard"] and n < 100:
        return f"heard and not seen: {k['heard']}" + (f" ({a} {k['name']})" if known else "")
    if way < .27 and k["trace"]:
        return f"left behind on the ground: {k['trace']}" + (f" ({a} {k['name']})" if known else "")
    return f"{what}, {r.choice(k['seen'])}"


# ------------------------------------------------------------ what people know
ASKS = re.compile(r"\b(birds?|animals?|beasts?|game|hunt\w*|flocks?|herds?|eggs?|nests?|creatures?|vermin|insects?|fish\w*|snares?|traps?|waters?|lagoons?|pools?|springs?)\b")


WATERS = re.compile(r"\b(waters?|lakes?|pools?|lagoons?|springs|meres?|ponds?|marsh(es)?)\b", re.I)


def _far(d):
    m = d * 22  # minutes on foot over open ground
    if m < 20:
        return "close by, a little way"
    if m < 55:
        return f"about {round(m / 10) * 10} minutes on foot"
    return next((x for n, x in ((80, "about an hour on foot"), (105, "about an hour and a half on foot"), (150, "about two hours on foot")) if m < n), f"about {round(m / 60)} hours on foot")


def way_to(w, p):
    """Which way a place lies from where the player is, and how far, as anybody says it who has been there."""
    q = w.place(w.here)
    d = math.dist((q["x"], q["y"]), (p["x"], p["y"]))
    return "right here" if d < .3 else f"{_far(d)} {_compass(q['x'], q['y'], p['x'], p['y'])} of here"


def _ways(w, npc, rid, spoken):
    """The waters somebody can point the way to when they are asked: those near home, or all of them for whoever is out on the land for a living."""
    waters = {i: w.place(i) for i, x in w.get("waters", {}).items() if region_of(w, i) == rid}
    named = {i for i, p in waters.items() if p["name"].lower() in spoken.lower()}
    if not named and not WATERS.search(spoken):
        return []
    home, roams = w.place(npc["home"]) or w.place(npc["place"]), HUNTS.search(npc["trade"].lower())
    known = [p for i, p in waters.items() if roams or w.get("waters")[i]["lasting"] and math.dist((home["x"], home["y"]), (p["x"], p["y"])) <= 10]
    known = sorted((p for p in known if not named or p["id"] in named), key=lambda p: math.dist((home["x"], home["y"]), (p["x"], p["y"])))[:4]
    return [f"The way to {p['name']}: {way_to(w, p)}." for p in known]


def talk(w, npc, spoken):
    """What somebody who lives here can say of the animals, when the talk comes round to them. Who hunts for a living knows roughly where they are and how many."""
    rid = region_of(w, npc["home"] or npc["place"])
    R = w.get("regions", {}).get(rid) or {}
    if not R.get("cast") or (npc["age"] or 0) < 8:
        return []
    low = spoken.lower()
    B = beasts(w, rid)
    K = {**{i: _list()[i] for i in R["cast"] if i in _list()}, **{i: nature(b) for i, b in B.items() if "@" not in i}}
    said = [k for k in K.values() if re.search(rf"\b{re.escape(last(k['name']))}(e?s)?\b", low)]
    ways = _ways(w, npc, rid, spoken)
    if not said and not ASKS.search(low):
        return ways
    r = rules.rng(w, "knows of", npc["id"])
    some = said[:3] or r.sample(sorted((k for k in K.values() if k["people"]), key=lambda k: k["name"]), min(3, sum(bool(k["people"]) for k in K.values())))
    L = [f"{k['name']}: {k['people']}" + (f" People say: {k['belief']}" if k["belief"] and r.random() < .6 else "") for k in some if k["people"]]
    if HUNTS.search(npc["trade"].lower()):
        here = {p["id"]: p for p in grounds(w, rid)}
        ids = [i for i, b in B.items() if any(last(b["name"]) == last(k["name"]) for k in said)] or sorted((i for i in B if nature(B[i])["size"] in (1, 2, 3)), key=lambda i: -sum(x["n"] for x in w.all("SELECT n FROM living WHERE kind=? AND place NOT LIKE '@%'", i)))[:3]
        for i in ids[:3]:
            at = [x for x in w.all("SELECT * FROM living WHERE kind=? AND n>=1 ORDER BY n DESC", i) if x["place"] in here][:2]
            L.append(f"{plural(B[i]['name'])} just now: " + ("; ".join(f"{'many' if numbers(w, here[x['place']], B[i]) == 3 else 'some' if numbers(w, here[x['place']], B[i]) == 2 else 'a few'} at {here[x['place']]['name']}, {way_to(w, here[x['place']])}" + (", nesting" if x["eggs"] >= 1 else "") for x in at) or "hardly any left in the country; they have gone where there is food"))
    return L + ways


def told(w, spoken):
    """A water somebody has named to the player is a place they know of from then on, and the way to it."""
    out = []
    for pid in w.get("waters", {}):
        p = w.place(pid)
        if p and not p["known"] and re.search(rf"\b{re.escape(p['name'])}\b", spoken):  # as a name is written: a long pool is not the Long Pool
            w.x("UPDATE places SET known=1 WHERE id=?", pid)
            w.x("UPDATE links SET known=1 WHERE a=? OR b=?", pid, pid)
            out.append(p["name"])
    return out


def at_home(w, spot, settled=True):
    """Who has lived in a country knows the animals of it by name: all but the rare ones. A newcomer knows what is common about farms and houses anywhere."""
    w.set("place", w.here)
    rid = region(w, spot)
    R = w.get("regions", {})[rid]
    knows = lambda k: k["rare"] <= 2 if settled else k["rare"] == 1 and {"farm", "houses"} & set(k["lands"])
    w.set("creatures", sorted({*w.get("creatures", []), *(i for i in R.get("cast", []) if i in _list() and knows(_list()[i]))}))
    for i, b in beasts(w, rid).items():
        if "@" in i and knows(nature(b)):
            w.x("UPDATE beasts SET known=1 WHERE name=?", b["name"])


# ------------------------------------------------------------ saves from before
def old(w):
    return w.get("regions") is None


def upgrade(w):
    """The country goes on from the day the save was left. Nothing that has been met, taken or told is changed."""
    w.x(SCHEMA)
    w.set("regions", {})
    if not w.get("begun"):
        return
    folk = w.get("neighbours") or []
    home = next((n["home"] for i in folk if (n := w.npc(i)) and n["home"]), None) or (w.here if w.get("origin", "hollin") != "hollin" else "yard")
    if w.get("origin", "hollin") != "road":
        at_home(w, home)
    arrive(w)
