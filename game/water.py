"""Thirst, water by the litre, rain caught in whatever stands out in it, and how a place that has no water of its own is supplied.

Where fresh water is free and close none of this is ever noticed: people drink as they go about. Only where it has to be carried does anybody think of it.

What an item holds is on the item: `litres` in it (in each, for several alike), `salt` in grams to the litre, `foul` from 0 to 1, and `holds` where it is not what such a thing usually holds.
`supply` in meta: {town: how it gets its water}, settled the first time the player is there and kept. `catching`: {item: what runs into it}. `rained`: what a household has by it from the last rain, in litres."""
import json
import math
import re

from . import rules
from .db import asleep, in_hollin

HOLDS = dict(cup=.3, mug=.4, beaker=.3, goblet=.3, ladle=.3, dipper=.4, bowl=.6, flask=1, bottle=1, canteen=1.5, gourd=1.5, waterskin=3, wineskin=3, skin=3, jug=2, ewer=2, kettle=2, pitcher=2.5, pot=4, basin=6, crock=6, jar=8,
             pail=8, bucket=9, urn=12, cauldron=20, keg=20, tub=40, cask=40, trough=60, barrel=120, vat=200, butt=300, cistern=1000)
MOUTH = dict(cup=.005, mug=.005, beaker=.005, goblet=.005, bowl=.03, jar=.015, crock=.03, pot=.03, urn=.03, pail=.05, bucket=.06, basin=.12, cauldron=.15, tub=.3, barrel=.3, trough=.7, butt=.5, vat=1, cistern=1.5)  # square metres; the rest are stopped, or as good as
AREA = [(re.compile(r"\bsail\b"), 8), (re.compile(r"\b(tarpaulin|awning|canvas sheet|tent)\b"), 4), (re.compile(r"\b(blanket|cloak|sheet|cloth)\b"), 2), (re.compile(r"\b(hide|pelt|fleece)\b"), 1.2), (re.compile(r"\b(coat|shirt|skirt|robe)\b"), .7)]
ROOF = 12
KG = 1.2  # what a litre weighs, in the measure of carry.py
PER_LITRE = 28  # of thirst; a mild idle day takes nearly three litres
FALL = (0, .25, .9, 2.5)  # millimetres an hour: about a metre and a quarter in a year of the game's weather
BY_THEM = 60  # litres a household has the jars to keep
CATCH = 6  # square metres of roof and cloth a household has running into them
FULL = 170
WET = re.compile(r"\b(soup|stew|broth|porridge|pottage|gruel)\b")
JUICY = re.compile(r"\b(apple|pear|plum|melon|berry|berries|fruit|cucumber)s?\b")
SALTED = re.compile(r"\b(salt|salted|brined|cured|jerky|charqui|pickled)\b")
SOLD = re.compile(r"^(?:\w+ )?(\w+) of (?:[\w-]+ ){0,3}water$")  # 'jar of spring water', at a stall
NOUN = r"(?:seep|spring|well|cistern|stream|brook|beck|pump)"
OWN = re.compile(r"\b(?:(?:streams?|becks?|brooks?|rivers?|fountains?|millrace|pumps?|cisterns?)|(?:a|its|own|deep|stone|village|town|sweet|good|public) wells?(?! \w+(?:ed|n|t)\b))\b", re.I)
NOT = re.compile(r"\b(no|without|nor|never)\b[^.;,]{0,25}$|\b(dry|salt|salty) $", re.I)
DRY = re.compile(r"\b(desert|parched|waterless|arid)\b", re.I)
WALK = re.compile(rf"\b([\w-]+)(?: and a half)? (minutes?|hours?)\b[^.]{{0,60}}\b{NOUN}\b|\b{NOUN}\b[^.]{{0,60}}?\b([\w-]+) (minutes?|hours?)\b", re.I)
HEADS = re.compile(r"\b(\d{1,2},?\d{3}|\d{2,3}|(?:\w+ )?(?:hundred|thousand))(?: \w+)? (?:people|souls|heads|inhabitants)\b", re.I)
N = {x: i for i, x in enumerate("nought one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())} | dict(a=1, an=1, half=.5, thirty=30, forty=40, fifty=50, sixty=60)
BEAST = [(re.compile(r"\bcamel", re.I), 120), (re.compile(r"\b(ox|oxen|cart|waggon|wagon)\b", re.I), 300), (re.compile(r"\b(donkey|mule|ass|pony|horse)s?\b", re.I), 70), (re.compile(r"\bllama", re.I), 30)]
ONE = 14  # litres a grown person can carry any distance, again and again
A_DAY = 5  # litres each, to drink and to cook with, where every one of them is carried
RUSH = [2, 1, 1, 1, 2, 6, 10, 11, 9, 7, 6, 5, 4, 3, 3, 4, 6, 8, 8, 6, 3, 2, 1, 1]  # when people go for it
AWAY = "off_water"  # on the road there or back, where the player cannot follow
SETTLED = ("town", "village", "hamlet")
SORTS = dict(
    queue=dict(one="water fetcher", many="people waiting with jars", rest=True, shifts=((0, 24),), does=("waiting their turn", "shifting a jar forward", "talking to whoever is next"), led=False, settles="You take your turn in the order you came.", belong=[],
               self="You have come for your household's water, as somebody does every day, and are waiting your turn.", voice="Ordinary; there is time to talk.", wants="To get your jars home before you are missed.", looks=("a head ring for the jar", "wet sleeves", "a yoke with two jars")),
    water=dict(one="water carrier", many="water carriers", rest=True, shifts=((7, 12), (9, 14), (15, 19)), does=("going from door to door with a yoke of jars", "resting a yoke on a step"), led=False, settles="Each of you has your own rows, and keeps to them.", belong=[],
               self="You carry water on your own back, for the far rows and for whoever cannot go for it, at so much a jar.", voice="Short of breath, and good-humoured about it.", wants="To be done before the heat, and to be paid by those who owe you.", looks=("a worn shoulder yoke", "bare feet", "a leather pad on the shoulder")))


# ------------------------------------------------------------ things that hold it
def _noun(it):
    from . import carry
    n = carry.noun(it)
    return n if n in HOLDS else n[:-1] if n[:-1] in HOLDS else ""


def holds(it):
    """How many litres go into a thing, or 0 if it is nothing to keep water in."""
    if it.get("holds"):
        return it["holds"]
    name, n = it["name"].lower(), _noun(it)
    if not n or it["kind"] in ("food", "drink", "remedy", "clothing", "material", "carcass", "animal", "service") or " of " in name or n == "skin" and not re.search(r"\b(water|wine)\b", name):
        return 0
    words = set(name.split())
    return HOLDS[n] * (.5 if {"small", "little"} & words else 1.6 if {"big", "large", "great"} & words else 1)


def open_topped(it):
    return _noun(it) in MOUTH


def taste(it):
    return "salt" if it["salt"] > 3 else "brackish" if it["salt"] > .8 else "foul" if it["foul"] > .5 else "stale" if it["foul"] > .25 else "fresh"


def says(it):
    """What is in it, in words, or ''."""
    if not it.get("litres"):
        return ""
    x = it["litres"] / (holds(it) or it["litres"])
    how = "a little" if x < .12 else "less than half full of" if x < .4 else "half full of" if x < .62 else "more than half full of" if x < .9 else "full of"
    return f"{how} {taste(it)} water"


def weight(it):
    return (it.get("litres") or 0) * KG * it["qty"]


def fresh(it):
    return it["salt"] <= .8 and it["foul"] <= .3


def _set(w, it, litres, salt=None, foul=None):
    it["litres"], it["salt"], it["foul"] = round(max(0, litres), 3), round(it["salt"] if salt is None else salt, 2), round(it["foul"] if foul is None else foul, 3)
    if it["litres"] < .01:
        it["litres"] = it["salt"] = it["foul"] = 0
    w.x("UPDATE items SET litres=?,salt=?,foul=? WHERE id=?", it["litres"], it["salt"], it["foul"], it["id"])


def mix(w, it, litres, salt=0, foul=0):
    """Water run into a thing. What is over the brim goes on the ground, mixed as it is."""
    if litres <= 0:
        return
    all_ = it["litres"] + litres
    _set(w, it, min(all_, holds(it)), (it["litres"] * it["salt"] + litres * salt) / all_, (it["litres"] * it["foul"] + litres * foul) / all_)


def single(w, it):
    """One of several alike, apart from the rest."""
    if it["qty"] <= 1:
        return it
    w.x("UPDATE items SET qty=qty-1 WHERE id=?", it["id"])
    cols = [k for k in it if k != "id"]
    new = w.x(f"INSERT INTO items({','.join(cols)}) SELECT {','.join('1' if k == 'qty' else k for k in cols)} FROM items WHERE id=?", it["id"]).lastrowid
    return w.one("SELECT * FROM items WHERE id=?", new)


def proper(w, it):
    """A jar of water, bought or given under that name, is a jar with water in it."""
    m = SOLD.match(it["name"].lower())
    if it["kind"] != "drink" or not m or m[1] not in HOLDS:
        return it
    n = m[1]
    w.x("UPDATE items SET name=?,kind='tool',tags='[]',litres=?,salt=0,foul=0,holds=0 WHERE id=?", f"water {n}" if n in ("jar", "skin", "butt") else n, HOLDS[n], it["id"])
    return w.one("SELECT * FROM items WHERE id=?", it["id"])


def own(w):
    """Every vessel within reach that is the player's to use, their own first."""
    from . import manifest
    rows = manifest.carried(w) + [i for i in manifest.items_at(w, w.here) if i["owner"] in ("", "player") or _lent(i)]
    return [i for i in rows if holds(i)]


def _lent(it):
    return (it["notes"] or "").startswith("lent by ")


# ------------------------------------------------------------ how a place gets its water
def _town(w, p):
    """The town or village a place is part of, as its key."""
    if p["kind"] not in SETTLED and not p["indoor"]:
        return None
    out = [q for q in (w.place(x) for x in sorted(w.near(1, p["id"]))) if q["kind"] in SETTLED and not q["indoor"]]
    done = w.get("supply", {})
    return next((q["id"] for q in out if q["id"] in done), next((q["id"] for q in out if q["id"] == p["id"]), out[0]["id"] if out else None))


def supply(w, p):
    """(the town a place belongs to, how it is supplied). Worked out from what is written of it; kept only by settle()."""
    if in_hollin(p):
        return None, None
    for k, s in w.get("supply", {}).items():
        if s.get("source") == p["id"]:
            return k, s
    k = _town(w, p)
    return (k, w.get("supply", {}).get(k) or judge(w, k)) if k else (None, None)


def scarce(w, p):
    """(the town, how it is supplied) where water has to be carried in, else (None, None)."""
    k, s = supply(w, p)
    return (k, s) if s and s["carried"] else (None, None)


def _count(said):
    said = said.lower().replace(",", "")
    if said.isdigit():
        return int(said)
    a, _, b = said.rpartition(" ")
    return int(N.get(a, 1) * dict(hundred=100, thousand=1000).get(b, 0))


def judge(w, k):
    from . import life, makeup, table
    near = [w.place(x) for x in sorted(w.near(1, k))]
    written = " ".join(f"{q['name']}. {q['description']} {' '.join(d if isinstance(d, str) else json.dumps(d) for d in q['details'] or [])}" for q in near)
    if any(not NOT.search(written[:m.start()]) for m in OWN.finditer(written)):
        return dict(carried=False)
    ids = json.dumps([q["id"] for q in near])
    sells = [p for p in w.all("SELECT * FROM prices WHERE kind='drink' AND place IN (SELECT value FROM json_each(?)) ORDER BY id", ids) if (m := SOLD.match(p["name"].lower())) and m[1] in HOLDS]
    if not DRY.search(written) and sum(bool(life.SALT.search(life.text(q))) for q in near) < 2:
        return dict(carried=False)
    said = written + " " + " ".join([x["text"] for x in w.all("SELECT text FROM area_lore WHERE place_id IN (SELECT value FROM json_each(?))", ids)] + [t for q in near for t in table.spoken_of(w, q)]
                                    + [t for n in dict.fromkeys(q["name"] for q in near if not q["indoor"]) for t in makeup.atlas(n)] + [f"{n['persona']} {n['private']} {n['bounds']}" for p in sells if (n := w.npc(p["seller"]))])
    nouns = [m.lower() for m in re.findall(rf"\b(seep|spring|well|cistern)s?\b(?= (?:is|has|runs|gives|lies|water)\b)|(?<=the )(seep|spring)\b", said, re.I) for m in m if m] + [x for p in sells for x in re.findall(r"\b(seep|spring|well|cistern)\b", p["name"].lower())] * 3
    noun = max(sorted(set(nouns)), key=nouns.count) if nouns else "spring"
    far = [round(float(x) * (60 if unit.startswith("hour") else 1)) for m in WALK.finditer(said) for a, unit in ((m[1] or m[3], (m[2] or m[4]).lower()),) if (x := N.get(a.lower(), a if a.isdigit() else None)) is not None]
    walk = next((x for x in far if 10 <= x <= 120), 50)
    heads = max([n for m in HEADS.finditer(said) if 40 <= (n := _count(m[1])) <= 20000], default=dict(town=1000, village=200).get(w.place(k)["kind"], 60))
    s = dict(carried=True, noun=noun, walk=walk, heads=heads, sells=[])
    for p in sells:
        n = w.npc(p["seller"])
        if n:
            s["sells"].append(_round(p, n, s, (w.get("base") or {}).get("stock", {}).get(p["id"], p["stock"])))
    return s


def _round(p, n, s, stock):
    """What one seller can bring in a day, and so how much there is in what they sell."""
    beast = next((x for r, x in BEAST if r.search(f"{n['persona']} {n['private']} {n['wants']} {n['sched']} {n['trade']}")), 0)
    trip = 2 * s["walk"] + 20
    trips, load = max(1, min(3, 400 // trip)), (beast + ONE) * .85  # the rest is the weight of what it is carried in
    kind = SOLD.match(p["name"].lower())[1]
    jar = max(1, min(HOLDS[kind], round(2 * trips * load / max(1, stock)) / 2))
    return dict(price=p["id"], who=n["id"], jar=jar, jars=min(stock, int(trips * load / jar)), load=round(load, 1), trip=trip, trips=min(trips, math.ceil(min(stock, trips * load / jar) * jar / load)))


def settle(w):
    """At the start of a turn, and every hour: how the town the player is in gets its water is settled once. If what is written speaks of a spring that was never put on the map, it is where it is said to be."""
    p = w.place(w.here)
    if not p or in_hollin(p) or any(x.get("source") == p["id"] for x in w.get("supply", {}).values()):
        return
    k = _town(w, p)
    if not k or k in w.get("supply", {}):
        return
    s = judge(w, k)
    if s["carried"]:
        s["source"] = _source(w, k, s)
    w.set("supply", {**w.get("supply", {}), k: s})
    if s["carried"]:
        stock(w)


def _source(w, k, s):
    from . import crowd
    t, pid = w.place(k), f"{k}_water"
    there = sorted((math.dist((q["x"], q["y"]), (t["x"], t["y"])), q["id"]) for q in (w.place(x) for x in w.near(5, k)) if re.search(rf"\b{s['noun']}\b", q["name"].lower()))
    if there:
        return there[0][1]
    r, far = rules.rng(w, "source", k), s["walk"] / 21
    around = [w.place(x) for x in w.near(8, k) if x != k]
    spots = [(t["x"] + far * math.cos(a), t["y"] + far * math.sin(a)) for a in (r.random() * math.tau for _ in range(12))]
    x, y = max(spots, key=lambda q: min((math.dist(q, (o["x"], o["y"])) for o in around), default=9))
    known = int(crowd.at_home(w, k))
    w.x("INSERT INTO places(id,name,kind,x,y,vx,vy,known,visited,indoor,tags,description,details) VALUES(?,?,'country',?,?,NULL,NULL,?,0,0,?,?,'[]')", pid, f"The {s['noun']}", round(x, 2), round(y, 2), known, json.dumps(["open", "water"]),
        f"Where the water comes from: a {s['noun']} that gives sweet water slowly and all day long, with the ground about it trodden hard by people carrying.")
    w.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES(?,?,?,'path',?,0,?,?)", k, pid, s["walk"], known, "the path people take out with empty jars", "the path people take back with full ones")
    w.set("waters", {**w.get("waters", {}), pid: dict(lasting=True, salt=False, size=.2)})
    return pid


def plenty(w):
    """Whether enough has fallen lately that most households have some by them."""
    return w.get("rained", 0) > 10


def _flow(s):
    return s["heads"] * A_DAY * 1.4 / 17  # litres an hour: enough for them all by day, and not much over


def queue(w, s, hour=None):
    """(how many are waiting at the spring, how many minutes that comes to)."""
    hour = int(rules.tod(w.minute) / 60) if hour is None else hour
    trips, served, q = s["heads"] * A_DAY / 12 * (.4 if plenty(w) else 1), _flow(s) / 12, 0
    for h in range(4, max(5, hour + 1)):
        q = max(0, q + trips * RUSH[h] / sum(RUSH) - served) if hour >= 4 else 0
    if 5 <= hour <= 20:
        q += trips * RUSH[hour] / sum(RUSH) / 12  # and those who have only just come
    return round(q), round(q / served * 60)


def others(s):
    """How many carry it for a living besides those who sell it by name: for those who cannot go, and have nobody who will."""
    cannot = s["heads"] * .12 * 3 / 2 - sum(x["jar"] * x["jars"] for x in s["sells"])
    each = max(1, min(3, 400 // (2 * s["walk"] + 20))) * ONE * .85
    return max(1 if s["heads"] > 300 else 0, min(12, math.ceil(cannot / each)))


# ------------------------------------------------------------ those who carry it, hour by hour
def _times(n, x, place, plenty_):
    """When a seller sets out: before they open, as many times as that leaves room for, and the rest from noon on."""
    from . import sim
    day = sim._parse(n["sched"])
    at_ = [t for t, p, *_ in day if p == place]
    opens = at_[0] if at_ else 480
    need = max(1, x["trips"] - plenty_)
    out, t = [], opens - x["trip"]
    while need and t >= 210:
        out.append(t); t -= x["trip"]; need -= 1
    t = max(720, opens)
    while need and t + x["trip"] <= 1260:
        out.append(t); t += x["trip"] + 60; need -= 1
    return sorted(out)


def errand(w, n, minute):
    """Where somebody who sells water is while they are fetching it, as (place, doing, tool), or None."""
    for s in w.get("supply", {}).values():
        for x in s.get("sells", []):
            if x["who"] == n["id"]:
                p, t = w.one("SELECT place FROM prices WHERE id=?", x["price"]), rules.tod(minute)
                for a in _times(n, x, p["place"] if p else "", plenty(w)):
                    if a <= t < a + x["trip"]:
                        there = a + s["walk"] <= t < a + s["walk"] + 20
                        return (s["source"], f"filling up at the {s['noun']}", None) if there else (AWAY, f"on the way to the {s['noun']}" if t < a + s["walk"] else "on the way back with the water", None)
    return None


def carriers(w):
    return [x["who"] for s in w.get("supply", {}).values() for x in s.get("sells", [])]


def stock(w):
    """What each seller has left at this hour: what they have brought today, less what has gone."""
    t, day = rules.tod(w.minute), rules.day(w.minute)
    for s in w.get("supply", {}).values():
        for x in s.get("sells", []):
            n, p = w.npc(x["who"]), w.one("SELECT * FROM prices WHERE id=?", x["price"])
            if not n or not p or n["doing"] == "dead":
                continue
            times = _times(n, x, p["place"], plenty(w))
            brought = x["jars"] * sum(a + x["trip"] <= t for a in times) / max(1, x["trips"])
            sold = x["jars"] * (.4 if plenty(w) else .96) * max(0, min(1, (t - 420) / 660))
            mine = x.get("bought", [0, 0])
            w.x("UPDATE prices SET stock=? WHERE id=?", max(0, round(brought - min(sold, brought * .97) - (mine[1] if mine[0] == day else 0))), p["id"])


def hour(w, sky, temp):
    mm = FALL[sky["rain"]] if temp >= 1 else 0
    if mm or w.get("rained", 0):
        w.set("rained", round(max(0, min(BY_THEM, w.get("rained", 0) + mm * CATCH) - 5 * A_DAY / 24), 2))
    if mm:
        rain(w, mm)
    elif w.get("catching") and sky["dry_hours"] >= 48:  # dust and salt have settled on it again
        w.set("catching", {k: {**v, "dirt": v["full"]} for k, v in w.get("catching").items()})
    w.x("UPDATE items SET foul=MIN(1,foul+?) WHERE litres>0", .001 if temp >= 12 else .0004)
    settle(w)
    stock(w)


# ------------------------------------------------------------ rain
def rain(w, mm):
    """An hour of it, into whatever stands open under the sky, whether or not anybody is by."""
    rigs, keep = w.get("catching", {}), {}
    rows = w.all("SELECT i.* FROM items i JOIN places p ON p.id=i.holder_id WHERE i.holder_type='place' AND p.indoor=0 AND i.inside=0 AND i.qty>0 AND i.kind NOT IN ('food','drink','material','clothing','remedy')")
    for it in rows:
        if not holds(it) or it["owner"] not in ("", "player") and not _lent(it) or w.val("SELECT 1 FROM items WHERE inside=? AND qty>0", it["id"]):
            continue
        mix(w, it, mm * MOUTH.get(_noun(it), .001))
        g = rigs.get(str(it["id"]))
        if g and g["place"] == it["holder_id"] and _still(w, g):
            first = min(mm, g["dirt"])
            mix(w, it, first * g["m2"] * .9, 9 if g["salt"] else 0, .5)
            mix(w, it, (mm - first) * g["m2"] * .9)
            keep[str(it["id"])] = {**g, "dirt": round(g["dirt"] - first, 2)}
    if keep != rigs:
        w.set("catching", keep)


def _still(w, g):
    return g["by"] == "roof" or bool(w.val("SELECT 1 FROM items WHERE id=? AND holder_type='place' AND holder_id=? AND qty>0", g["by"], g["place"]))


def catch_rain(w, a, c):
    """Set a vessel out under the sky, with or without something for the rain to run off into it."""
    from . import actions, carry, life
    it, p = actions.item(w, a.target), w.place(w.here)
    if not it or not holds(it):
        c.fact("That is nothing to catch water in.")
        return
    if p["indoor"]:
        c.fact("There is a roof over it here. It would have to stand outside.")
        return
    off = actions.item(w, a.weapon) or actions.item(w, a.to)
    roof = not off and re.search(r"\b(roof|eaves?|thatch|gutter)\b", f"{a.detail} {a.weapon} {a.to}".lower())
    if roof and not (p["kind"] in SETTLED or w.val("SELECT 1 FROM links l JOIN places q ON q.id=CASE WHEN l.a=? THEN l.b ELSE l.a END WHERE (l.a=? OR l.b=?) AND l.minutes<=2 AND q.indoor=1", p["id"], p["id"], p["id"])):
        c.fact("There is no roof here to run anything off.")
        roof = None
    it = single(w, it)
    if it["holder_type"] == "player":
        c.became[a.target] = f"i{actions.move_item(w, it, 'place', w.here, '')}"
    said = f"The {it['name']} stands out under the sky."
    if off and off["id"] != it["id"]:
        if off["holder_type"] == "player":
            off = w.one("SELECT * FROM items WHERE id=?", actions.move_item(w, off, "place", w.here, "", 1))
        m2 = next((n for r, n in AREA if r.search(off["name"].lower())), {carry.SMALL: .02, carry.MIDDLING: .2, carry.LARGE: .5}.get(carry.size(off), 1.5))
        said = f"The {off['name']} is set to run into the {it['name']}."
    if off or roof:
        k, _ = supply(w, p)
        salt = sum(bool(life.SALT.search(life.text(w.place(q)))) for q in w.near(1, p["id"])) > 0
        full = 2 if roof else 1
        w.set("catching", {**w.get("catching", {}), str(it["id"]): dict(by="roof" if roof else off["id"], place=w.here, m2=ROOF if roof else m2, salt=salt, full=full, dirt=full)})
        said = f"The {it['name']} stands where the roof runs off." if roof else said
    c.fact(said)
    c.pass_time(10 if off or roof else 2)


# ------------------------------------------------------------ drinking
def here(w, p=None):
    """The water that is to be had for the taking where the player is: dict(salt, foul, rate in litres a minute, wait, what), or None."""
    from . import life
    p = p or w.place(w.here)
    k, s = supply(w, p)
    if s and s["carried"] and s.get("source") == p["id"]:
        return dict(salt=0, foul=0, rate=6, wait=queue(w, s)[1], what=f"the {s['noun']}")
    if in_hollin(p) or s and not s["carried"]:
        return dict(salt=0, foul=0, rate=8, wait=0, what="the water people use here")
    kind, n = life.water(w, p)
    if kind == "brine":
        return dict(salt=120, foul=.1, rate=20, wait=0, what="salt water")
    t = life.text(p)
    if not p["indoor"] and life.SEA.search(t) and "water" in p["tags"]:
        return dict(salt=35, foul=0, rate=20, wait=0, what="the sea")
    if not p["indoor"] and (any(not NOT.search(t[:m.start()]) for m in OWN.finditer(t)) or re.search(r"\bspring\b", p["name"].lower())):
        return dict(salt=0, foul=0, rate=8, wait=0, what="running water")
    if kind == "fresh":
        lasting = "water" in p["tags"] or w.get("waters", {}).get(p["id"], {}).get("lasting")
        return dict(salt=0, foul=.1 if lasting else .5, rate=10, wait=0, what="standing water" if lasting else "what lies in the puddles")
    if not s and not p["indoor"] and {"forest", "bog"} & set(p["tags"]):
        return dict(salt=0, foul=.05, rate=4, wait=0, what="a trickle under the trees")
    return None


def dries(w, minutes, activity, p, temp, sky):
    """How much thirstier so long makes anybody, asleep or at work, in this heat."""
    from . import carry
    if w.me["thirst"] > 110:  # the body holds on to what it has left
        minutes = minutes * .5
    if activity == "sleep":
        return minutes * .035 * (1 + max(0, temp - 18) * .02)
    rate = .11 if activity == "work" else .1 + .02 * carry.burden(w) if activity == "travel" else .065
    hot = max(0, temp - 18) * .05
    if not p["indoor"] and temp > 10:
        hot += (.2 if rules.light(w, w.minute) == "daylight" and sky["cloud"] < 2 else 0) + .03 * sky["wind"]
    return minutes * rate * (1 + (hot / 2 if p["indoor"] else hot))


def sip(w, me, p, seen):
    """What anybody does without thinking: drinks where there is good water to drink, or from what they have by them."""
    if me["thirst"] < 20:
        return
    spot = here(w, p)
    if spot and spot["salt"] == 0 and spot["foul"] <= .1:
        me["thirst"] = 10
        return
    if me["thirst"] < 40:
        return
    for v in sorted((i for i in own(w) if i["litres"] and fresh(i)), key=lambda i: (-i["foul"], i["litres"])):
        v = single(w, v)
        n = min(v["litres"], (me["thirst"] - 10) / PER_LITRE)
        me["thirst"] -= n * PER_LITRE
        _set(w, v, v["litres"] - n)
        if not v["litres"]:
            seen.add(f"You drink the last of the water in the {v['name']}.")
        if me["thirst"] < 20:
            break


def gulp(w, litres, salt, foul, c):
    me = w.me
    me["thirst"] = max(0, min(FULL - 1, me["thirst"] - PER_LITRE * litres * max(-1.5, 1 - salt / 12)))
    w.set("player", me)
    if rules.rng(w, "foul", w.minute, w.turn).random() < foul * litres * .6:
        from . import harm
        harm.add_poison(w, "player", 1)
    c.fact("It is salt, and leaves you thirstier than you were." if salt > 12 else "It is brackish, and does you little good." if salt > 3 else "It tastes of salt." if salt > .8 else "It tastes foul." if foul > .5 else "It has a stale taste." if foul > .25 else "It is good water.")


def fed(w, me, it):
    """What food and other drink do to thirst."""
    name = it["name"].lower()
    n = 14 if SALTED.search(name) else -12 if WET.search(name) else -8 if JUICY.search(name) else (2 if "spirit" in (it["tags"] or "") else -14) if it["kind"] == "drink" else 0
    me["thirst"] = max(0, min(FULL - 1, me["thirst"] + n))


def drink(w, a, c):
    from . import actions
    it = actions.item(w, a.target)
    if it:
        it = proper(w, it)
    if it and not holds(it):
        actions.do_eat(w, a, c)
        return
    if it and not it["litres"]:
        c.fact(f"The {it['name']} is empty.")
        return
    want = max(.3, min(1.5, w.me["thirst"] / PER_LITRE))
    spot = here(w)
    if not it and not spot:
        it = next((i for i in sorted(own(w), key=lambda i: (not fresh(i), -i["litres"])) if i["litres"]), None)
    if it:
        it = single(w, it)
        n = min(want, it["litres"])
        salt, foul = it["salt"], it["foul"]
        c.fact(f"You drink from the {it['name']}.")
        _set(w, it, it["litres"] - n)
        gulp(w, n, salt, foul, c)
        c.fact(f"The {it['name']} is {'empty' if not it['litres'] else says(it)} now.")
    elif spot:
        c.fact(f"You drink your fill: {spot['what']}.")
        gulp(w, want, spot["salt"], spot["foul"], c)
    else:
        c.fact("There is nothing here to drink.")
        return
    c.pass_time(3)


def fill(w, a, c):
    from . import actions, carry
    it = actions.item(w, a.target) or next((i for i in own(w) if actions._words(a.target) and actions._words(a.target) <= actions._words(i["name"])), None)
    src = actions.item(w, a.to)
    if src:
        pour(w, a.model_copy(update=dict(target=a.to, to=a.target)), c)
        return
    it = proper(w, it) if it else it
    if not it or not holds(it):
        c.fact("That is nothing to carry water in.")
        return
    if carry.within(w, it["id"]):
        c.fact(f"There are things in the {it['name']}.")
        return
    spot = here(w)
    if not spot:
        k, s = scarce(w, w.place(w.here))
        c.fact("There is no water here to fill it from." + (" What there is in the houses has been carried here." if s else ""))
        return
    it = single(w, it)
    c.became[a.target] = f"i{it['id']}"
    want = holds(it) - it["litres"]
    if it["holder_type"] == "player":
        want = min(want, max(0, (2.6 * carry.strength(w) - carry.load(w)) / KG))
    if want < .05:
        c.fact(f"The {it['name']} is full already." if holds(it) - it["litres"] < .05 else "You could not lift any more.")
        return
    if spot["wait"] >= 3:
        c.fact(f"There are others before you, and you wait your turn, about {rules_minutes(spot['wait'])}.")
    c.pass_time(max(2, round(spot["wait"] + want / spot["rate"])))
    if c.seen.cut in ("dead", "rescued"):
        return
    mix(w, it, want, spot["salt"], spot["foul"])
    c.fact(f"You fill the {it['name']} from {spot['what']}. It is {says(it)}.")


def rules_minutes(n):
    return f"{round(n / 5) * 5 or 5} minutes" if n < 55 else "an hour" if n < 75 else f"{n / 60:.1f} hours".replace(".0", "")


def pour(w, a, c):
    """Out of one thing into another, for somebody to drink, or on the ground."""
    from . import actions, regard, sim, vectors
    it = actions.item(w, a.target)
    it = proper(w, it) if it else None
    if not it or not it.get("litres"):
        c.fact("There is no water in that to pour.")
        return
    to = actions.item(w, a.to)
    who = None if to else actions.person(w, a.to) if a.to else None
    if to and holds(to) and to["id"] != it["id"]:
        it, to = single(w, it), single(w, to)
        n = min(it["litres"], holds(to) - to["litres"], a.quantity if 0 < a.quantity < 1 else 9999)
        if n < .05:
            c.fact(f"The {to['name']} is full.")
            return
        mix(w, to, n, it["salt"], it["foul"])
        _set(w, it, it["litres"] - n)
        c.fact(f"You pour from the {it['name']} into the {to['name']}, which is {says(to)} now. The {it['name']} is {says(it) or 'empty'}.")
    elif who:
        if asleep(who):
            c.fact(f"{sim.label(who)} is asleep.")
            return
        it = single(w, it)
        bad = not fresh(it)
        _set(w, it, it["litres"] - .5)
        c.addressed.append(who["id"])
        c.fact(f"{sim.label(who)} drinks from your {it['name']}{', and pulls a face' if bad else ''}. It is {says(it) or 'empty'} now.")
        c.line(f"{w.me['name']} gives {who['name']} a drink of water.")
        if not bad:
            regard.grow(w, who["id"], "water")
        vectors.remember(w, who["id"], f"{w.me['name'] if who['knows_player'] else 'A stranger'} gave you a drink of water{', and it was bad' if bad else ''}.", "event")
    elif to or a.to and not re.search(r"\b(ground|out|away|floor|dirt|earth)\b", a.to.lower()):
        c.fact("That is nothing to pour it into.")
        return
    else:
        it = single(w, it)
        _set(w, it, 0)
        c.fact(f"You empty the {it['name']} on the ground.")
    c.pass_time(1)


def boil(w, it, c):
    """Over a fire, in something that will stand one. It cures what is foul and does nothing for salt."""
    from . import actions
    if not actions.reach_tags(w) & {"fire", "flame"} and not {"home", "warm"} & set(w.place(w.here)["tags"]):
        c.fact("There is no fire here to boil it on.")
    elif _noun(it) in ("waterskin", "wineskin", "skin", "gourd", "tub", "barrel", "cask", "keg", "butt", "trough") or re.search(r"\b(wood|wooden|leather|hide)\b", f"{it['name']} {it['material'] or ''}".lower()):
        c.fact(f"The {it['name']} would not stand a fire.")
    else:
        _set(w, it, it["litres"] * .93, it["salt"] / .93, 0)
        c.pass_time(25)
        c.fact(f"You boil the water in the {it['name']} and let it cool.")


def slop(w, minutes):
    """What goes over the brim on the road."""
    for i in w.all("SELECT * FROM items WHERE holder_type='player' AND litres>0"):
        if open_topped(i) and minutes > 5:
            _set(w, i, i["litres"] * max(.6, 1 - .0015 * minutes))


# ------------------------------------------------------------ buying it, and being given it
def is_sold(p):
    m = SOLD.match(p["name"].lower()) if p["kind"] == "drink" else None
    return m[1] if m and m[1] in HOLDS else ""


def _measure(w, p):
    return next((x["jar"] for s in w.get("supply", {}).values() for x in s.get("sells", []) if x["price"] == p["id"]), min(4, HOLDS[is_sold(p)]))


def _room(w):
    return [i for i in own(w) if fresh(i) and i["qty"] == 1 and holds(i) - i["litres"] > .1 and not w.val("SELECT 1 FROM items WHERE inside=? AND qty>0", i["id"])]


def _to_lend(w, p, n):
    """How many of the seller's own jars it would take, beyond what the player has room for."""
    jar = _measure(w, p)
    return math.ceil(max(0, n * jar - sum(holds(i) - i["litres"] for i in _room(w)) - .3) / jar)


def refuses(w, p, n, seller):
    """Why it cannot be sold, or ''. Nobody gives their jars away with the water."""
    from . import sim
    need = _to_lend(w, p, n)
    out = w.val("SELECT COALESCE(SUM(qty),0) FROM items WHERE owner=? AND notes LIKE 'lent by %' AND (holder_type='player' OR holder_type='place' AND (holder_id<>? OR litres>0))", seller["id"], p["place"])
    return "" if not need or need + out <= 2 else f"{sim.label(seller)} lends out no more than two {is_sold(p)}s at a time, and you have nothing else here to put it in."


def sold(w, p, n, seller, c):
    """The water goes into whatever the player has, and the rest is lent out in the seller's own. Returns the id of one that has some of it."""
    from . import actions
    jar, noun = _measure(w, p), is_sold(p)
    left, need, got = n * jar, _to_lend(w, p, n), None
    for i in sorted(_room(w), key=lambda i: not _lent(i)):
        x = min(left, holds(i) - i["litres"])
        if x > .05:
            mix(w, i, x)
            left, got = left - x, i["id"]
            c.fact(f"It is poured into your {i['name']}, which is {says(i)} now." if not _lent(i) else f"The {i['name']} is filled up again.")
    for _ in range(need):
        iid = actions.make_item(w, f"water {noun}" if noun in ("jar", "skin") else noun, "tool", [], "place", w.here, "", "clay" if noun == "jar" else "", notes=f"lent by {seller['name'] if seller['known_name'] else 'whoever sold the water'}, to go back empty")
        w.x("UPDATE items SET litres=?,holds=?,owner=? WHERE id=?", min(jar, left), jar, seller["id"], iid)
        left -= min(jar, left)
        got = actions.into_hands(w, w.one("SELECT * FROM items WHERE id=?", iid)) or iid
        c.fact(f"The {noun} is lent, and is to come back.")
    S = w.get("supply", {})
    for s in S.values():
        for x in s.get("sells", []):
            if x["price"] == p["id"]:
                day, was = rules.day(w.minute), x.get("bought", [0, 0])
                x["bought"] = [day, (was[1] if was[0] == day else 0) + n]
                w.set("supply", S)
    return got


def offered(w, npc):
    """Whether somebody could spare the player a drink, and it would be worth the asking: only where water is carried, and only to somebody who is dry."""
    k, s = scarce(w, w.place(w.here))
    return bool(s) and s.get("source") != w.here and w.me["thirst"] >= 45 and w.get("spared", {}).get(npc["id"]) != rules.day(w.minute)


def spare(w, npc):
    """A cup or two of their own."""
    from . import regard, sim
    regard.turn_done(w, npc["id"], 1)
    me, day = w.me, rules.day(w.minute)
    me["thirst"] = max(0, me["thirst"] - PER_LITRE)
    w.set("player", me)
    w.set("spared", {**{k: d for k, d in w.get("spared", {}).items() if d == day}, npc["id"]: day})
    return f"{sim.label(npc)} gives you a drink of water.", f"You have given {me['name']} a drink of your water."


# ------------------------------------------------------------ telling it
WORDS = ((110, "weak with thirst"), (85, "parched"), (60, "thirsty"), (40, "could drink"))
FELT = ((60, "Your mouth is dry and you want water."), (85, "Your tongue sticks to the roof of your mouth, and you are slower for it."), (110, "You are light-headed with thirst, and your hands are not steady."))


def slow(me):
    return .3 if me.get("thirst", 0) > 110 else .15 if me.get("thirst", 0) > 85 else 0


def blunts(me):
    return 2 if me.get("thirst", 0) > 110 else 1 if me.get("thirst", 0) > 85 else 0


def view(w):
    """For the referee."""
    spot = here(w)
    return f"{spot['what']}, for the taking" if spot else "none for the taking"


def scene(w, p):
    """What can be seen of it by anybody."""
    k, s = scarce(w, p)
    if not s or p["indoor"]:
        return ""
    if s.get("source") == p["id"]:
        n = queue(w, s)[0]
        return f"Waiting here for water: {'nobody' if not n else 'one or two people' if n < 3 else f'about {round(n / 5) * 5 or 5} people'}, each with something to carry it in."
    sky = w.get("weather")
    return "It is raining on the roofs, and people have put out whatever they own that holds water." if sky["rain"] and rules.temperature(w, w.minute, sky) >= 1 else ""


def slots(w, p, sort):
    k, s = scarce(w, p)
    if not s:
        return 0
    return min(7, queue(w, s)[0]) if sort == "queue" else min(3, others(s))


def about(w, p):
    """The sorts of people to be met with here because of it."""
    k, s = scarce(w, p)
    if not s or p["indoor"] or k not in w.get("supply", {}):
        return []
    if s.get("source") == p["id"]:
        return ["queue"]
    shops = {w.val("SELECT place FROM prices WHERE id=?", x["price"]) for x in s["sells"]}
    out = sorted(q for q in w.near(1, k) if not w.place(q)["indoor"] and w.place(q)["kind"] in SETTLED and q not in shops)
    return ["water"] if others(s) and out and p["id"] == rules.rng(w, "rows", k).choice(out) else []


def home_of(w, pid):
    """The town whose people come to a spring."""
    return next((k for k, s in w.get("supply", {}).items() if s.get("source") == pid), None)


def _dear(w, s):
    """Why they do not all simply buy it: what it costs, against a day's pay of forty, or how little of it there is to be had."""
    rows = [(x, w.one("SELECT copper FROM prices WHERE id=?", x["price"])) for x in s["sells"]]
    if not rows:
        return ""
    cost = min(5 * A_DAY / x["jar"] * p["copper"] for x, p in rows if p)
    homes = max(1, round(sum(x["jar"] * x["jars"] for x in s["sells"]) / (5 * A_DAY)))
    if cost >= 24:
        return " Few could live by buying it: a household's water for a day would cost " + ("more than a day's pay." if cost > 40 else "most of a day's pay.")
    return f" It is not dear to buy, but what is brought to sell in a day would do for about {homes} household{'s' * (homes > 1)}, and it is soon gone."


def known(w, npc):
    """What anybody who lives where water is carried knows of it: nothing at all where it is not."""
    p = w.place(npc["home"]) if npc["home"] else None
    k, s = scarce(w, p) if p else (None, None)
    if not s or k not in w.get("supply", {}):
        return []
    mine = next((x for x in s["sells"] if x["who"] == npc["id"]), None)
    names = [f"{w.npc(x['who'])['name']} sells it at {w.place(w.val('SELECT place FROM prices WHERE id=?', x['price']))['name']}, {x['jar']:g} litres to the {is_sold(w.one('SELECT * FROM prices WHERE id=?', x['price']))}, to those near by who cannot go or would rather not" for x in s["sells"] if not mine and w.npc(x["who"])]
    m = others(s)
    L = [f"There is no fresh water in the place itself. It is fetched from the {s['noun']}, about {s['walk']} minutes' walk each way, where it runs slowly and people wait their turn, longest in the early morning.",
         f"Nearly every household sends somebody of its own for it, most days twice.{_dear(w, s)}",
         *([f"{'. '.join(names)}."] if names else []), *([f"{'Somebody else carries' if m == 1 else f'{m} others carry'} it on their own backs for the far rows and for the old."] if m else []),
         "When it rains, every roof, cloth and pot is put to catching it, the first of it is thrown away, and few buy any for days after.",
         "It is an ordinary worry, like firewood: you speak of it when it comes up, and do not explain it to somebody who lives here."]
    if mine:
        L.append(f"You bring it yourself: {mine['trips']} journeys on a dry day, about {mine['load']:g} litres at a time, the first long before you open. You sell about {mine['jars']} a day of {mine['jar']:g} litres each, poured into what people bring, or lent in one of yours. After rain you sell less than half, and make fewer journeys.")
    return L


def mood(w, npc):
    """How it stands just now, for somebody who lives there."""
    p = w.place(npc["home"]) if npc["home"] else None
    k, s = scarce(w, p) if p else (None, None)
    if not s:
        return ""
    d = w.get("weather")["dry_hours"] // 24
    return "Water: it has rained lately, and most have some by them." if plenty(w) else f"Water: no rain for {d} days, and every drop is being carried." if d >= 4 else "Water: what the last rain gave is about gone."


# ------------------------------------------------------------ worlds from before
def old(w):
    return "thirst" not in w.me or not w.val("SELECT 1 FROM pragma_table_info('items') WHERE name='litres'")


def upgrade(w):
    """Whoever is being played has drunk as people do."""
    for col in ("litres", "salt", "foul", "holds"):
        if not w.val("SELECT 1 FROM pragma_table_info('items') WHERE name=?", col):
            w.x(f"ALTER TABLE items ADD COLUMN {col} REAL DEFAULT 0")
    w.set("player", {**w.me, "thirst": 15})
