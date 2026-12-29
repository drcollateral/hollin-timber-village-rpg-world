"""The people a town is full of: those who go by, those who do the town's own work, and caravans that come and go. Those of one sort are much alike, and keep like hours.
What sorts a town has is not decided here. It is read out of what is already written of the place, once (makeup.py); until then there are only people going by.
Each of them is always the same person, with a face and hours of their own, worked out and not kept. One who is spoken to becomes a person like any other, and stays one.
A sort may have a first, a second and a third, if that is how it runs itself. Those are written as everybody else of note is written (leaders.py)."""
import json
import math

from . import rules, water
from .db import in_hollin

FOLK = dict(one="townsperson", many="people going by", slots=9, shifts=((7, 11), (9, 13), (12, 16), (15, 19), (17, 21)), rest=True, does=("going by with a basket", "talking to a neighbour", "waiting for somebody", "looking at the sky"),
    self="You live here and are on your way somewhere. You are civil for as long as it costs nothing.", voice="Ordinary and a little hurried.", wants="To get your errand done.", looks=("a plain brown coat", "a shawl and stout shoes", "sleeves rolled up"))
HOURS = {"by day": ((6, 16), (7, 17), (8, 18)), "early": ((4, 12), (5, 13)), "late": ((12, 21), (14, 23)), "in turns, day and night": ((6, 14), (14, 22), (22, 6))}
SLOTS = dict(few=2, some=4, many=7)
TRAITS = ("You are new to it, and careful.", "You have been at it for years.", "You talk more than you should.", "Your feet hurt.", "You have a child at home and speak of it.", "You owe somebody a little money.", "You like a joke.", "You are easily put out.")
FACES = ("grey-bearded", "freckled", "broad", "thin", "gap-toothed", "red-haired", "bald", "very tall", "short", "sunburnt", "stooping", "sharp-faced", "round-faced", "one-eyed", "limping", "hollow-cheeked")
FIRST = "Aldith Bram Corra Dunstan Edda Fenn Gerrit Hanne Ivo Jorun Kester Lisbet Maddoc Nessa Orrin Petra Quen Rafe Sunniva Tobin Una Verrick Wilmot Yselle Ansel Berrin Cass Dorrit Emmot Garrick Hild Isolde Joss Kerrin Lorne Mirren Osric Perrin Runa Selwyn Thea Ulf Wenna".split()
LAST = "Arkwell Birtle Cray Dunmore Eller Fossick Garth Hobday Inskip Jarrow Kettle Loam Mudge Nettle Oxley Pannier Quarrel Rudge Stannard Tull Umber Varley Wicken Yarrow Ashby Brock Cobb Dray Farrow Gannet Hask Kemp Lister Marl Noake Pell Rooke Sedge Thrale Wain".split()


GONE = "off_caravan"  # not a place: on some road, where the player cannot follow


# ------------------------------------------------------------ towns, and what each has
def town(w, pid=None):
    """(its key, what it has), or (None, None). It is settled the first time the player is there, and stays so."""
    p, towns = w.place(pid or w.here), w.get("towns", {})
    if not p or p["kind"] not in ("town", "village") or in_hollin(p):
        return None, None
    for k in towns:
        q = w.place(k)
        if q and math.dist((p["x"], p["y"]), (q["x"], q["y"])) < 1:
            return k, towns[k]
    return None, None


def _found(w):
    p = w.place(w.here)
    if town(w)[0] or not p or p["kind"] not in ("town", "village") or in_hollin(p):
        return
    out = [q for q in (w.place(x) for x in sorted(w.near(1))) if q["kind"] == p["kind"] and not q["indoor"]]
    if out:
        w.set("towns", {**w.get("towns", {}), next((q["id"] for q in out if q["id"] == p["id"]), out[0]["id"]): dict(ranks={})})


def at_home(w, key):
    """Whether this is the town the player has lived in for years."""
    near = w.near(1, key)
    return any((n := w.npc(i)) and n["home"] in near for i in w.get("neighbours") or [])


def sort_of(t, g):
    return FOLK if g == "folk" else water.SORTS[g] if g in water.SORTS else t["sorts"][g]


def sorts(w, p):
    """Which sorts are to be met with out of doors in one place."""
    key, t = town(w, p["id"])
    if not t or p["indoor"]:
        return water.about(w, p)
    now = set(inside(w, key, t))
    return [g for g, s in t.get("sorts", {}).items() if p["id"] in s["where"] and (not s.get("caravan") or g in now)] + water.about(w, p) + ["folk"]


def inside(w, key, t):
    """The caravans that are in a town now. One whose people have days of their own, written already, is in when they are, and no other timetable is made up for it."""
    out, near = [], w.near(1, key)
    for g, s in t.get("sorts", {}).items():
        c = s.get("caravan")
        if c and not c["every"]:
            if any(w.val("SELECT place FROM npcs WHERE name=? AND doing<>'dead'", n) in near for n in s["belong"]):
                out.append(g)
        elif c:
            since = w.minute - (c["first"] * 1440 + 540)
            if since >= 0 and since % (c["every"] * 1440) < c["stays"] * 1440 - 60:
                out.append(g)
    return out


# ------------------------------------------------------------ who is about
def _who(w, p, sort, s, i):
    """Everything about one of them, which is the same whenever it is asked."""
    r = rules.rng(w, "crowd", p["id"], sort, i)
    a, b = s["shifts"][i % len(s["shifts"])]
    face, look = FACES[(r.randrange(16) + 5 * i) % 16], r.choice(s["looks"])
    return dict(id=f"crowd_{p['id']}_{sort}_{i}", ref=f"x{sort}n{i}", sort=sort, a=a, b=b, doing=r.choice(s["does"]), face=face, look=look, age=r.randint(18, 60), pronouns=r.choice(("she/her", "he/him", "she/her", "he/him", "they/them")),
                trait=r.choice(TRAITS), first=r.randrange(len(FIRST)), last=r.randrange(len(LAST)), epithet=f"{'an' if face[0] in 'aeiou' and not face.startswith('one') else 'a'} {face} {s['one']}", coin=r.randint(10, 160))


def about(w, pid=None):
    """Those about in a place now who are not yet people the player has had to do with."""
    p = w.place(pid or w.here)
    if not p or p["indoor"] or w.get("crowd_off"):
        return []
    t, rest, out = rules.tod(w.minute) / 60, rules.is_rest(w.minute), []
    for sort in sorts(w, p):
        s = sort_of(town(w, p["id"])[1], sort)
        for i in range(water.slots(w, p, sort) if sort in water.SORTS else s["slots"] if p["kind"] == "town" else (s["slots"] + 2) // 3):
            x = _who(w, p, sort, s, i)
            if (x["a"] <= t < x["b"] if x["a"] < x["b"] else t >= x["a"] or t < x["b"]) and (s["rest"] or not rest) and not w.npc(x["id"]):
                out.append(x)
    return out


def words(w):
    """[(how many of whom, doing what)], for the page and for the scene."""
    out, t = {}, town(w)[1]
    for x in about(w):
        out.setdefault(x["sort"], []).append(x)
    SORTS = {k: sort_of(t, k) for k in out}
    return [(f"{_count(len(v))} {SORTS[k]['one'] if len(v) == 1 and k != 'folk' else SORTS[k]['many']}", " or ".join(sorted({x["doing"] for x in v})[:2])) for k, v in out.items()]


def _count(n):
    return ("no", "one", "two", "three", "four", "five", "six")[n] if n < 7 else "several"


def refs(w):
    here = about(w)
    seen = "; the player has known them by sight for years" if here and at_home(w, town(w)[0] or water.home_of(w, w.here)) else ""
    return [f"{x['ref']} = {x['epithet']}; {x['look']}{seen}" for x in here][:14]


def person(w, ref):
    """One of them by their id on the page, or by what they are ('porter'), made into a person like any other. None if nobody of the sort is about."""
    ref = (ref or "").strip().lower().removeprefix("the ").removeprefix("a ")
    here, t = about(w) if ref else [], town(w)[1]
    called = lambda x: (sort_of(t, x["sort"])["one"], sort_of(t, x["sort"])["many"], x["epithet"], x["epithet"].split(" ", 1)[1])
    x = next((x for x in here if x["ref"] == ref), None) or next((x for x in here if ref in called(x)), None)
    return meet(w, x) if x else None


def meet(w, x):
    from . import actions
    here, (key, t) = w.here, town(w)
    key = key or water.home_of(w, here)
    s, home = sort_of(t, x["sort"]), at_home(w, key)
    taken = {n["name"].split()[0].lower() for n in w.all("SELECT name FROM npcs")}
    first = next((f for f in FIRST[x["first"]:] + FIRST[:x["first"]] if f.lower() not in taken), FIRST[x["first"]])
    away = "off_" + x["id"]  # wherever they are when they are not here, it is nowhere the player can follow
    sched = "; ".join(f"{h} {where}" for h, where in sorted(((x["a"], f"{here} {x['doing']}"), (x["b"], f"{away} elsewhere"))))
    w.x("INSERT INTO npcs(id,name,age,pronouns,trade,roles,home,look,epithet,persona,voice,wants,private,bounds,sched,rest_sched,variants,talk,is_local,coin,known_name,knows_player,place,doing) "
        "VALUES(?,?,?,?,?,'[]',?,?,?,?,?,?,'[]',?,?,?,'[]',4,0,?,0,?,?,?)",
        x["id"], f"{first} {LAST[x['last']]}", x["age"], x["pronouns"], s["one"], here if t else key or here, f"{x['face'].capitalize()}. {x['look'][0].upper() + x['look'][1:]}.", x["epithet"], f"{s['self']} {x['trait']}" + ("" if home else " You owe a stranger nothing."), s["voice"], s["wants"],
        "You know your own work, the people you do it with, and what everybody hereabouts says. You know no secrets, and nothing of far places but what is said.", sched, sched if s["rest"] else f"0 {away} elsewhere", x["coin"], int(home), here, x["doing"])
    if home and not s.get("caravan"):  # they have passed each other for years
        w.set("neighbours", [*w.get("neighbours"), x["id"]])
    if s.get("keeps_order"):
        actions.make_item(w, "staff", "tool", [], "npc", x["id"], "right hand", "", x["id"])
    return w.npc(x["id"])


def is_one(n):
    return n["id"].startswith("crowd_")


def heed(w, folk, c):
    """Of those present, whoever has any call to answer. One the player spoke to an hour ago is about their own business again."""
    talk = {k: t for k, t in w.get("talking", {}).items() if w.turn - t <= 2}
    talk.update({n["id"]: w.turn for n in folk if is_one(n) and n["id"] in c.addressed})
    out = [n for n in folk if not is_one(n) or n["id"] in talk]
    if c.spoke and not out and not c.addressed:  # said to nobody in particular, with nobody but strangers to hear it
        near = [n for n in folk if is_one(n)] or [meet(w, x) for x in about(w)[:1]]
        for n in near[:1]:
            c.addressed.append(n["id"]); talk[n["id"]] = w.turn; out = [n]
    if talk != w.get("talking", {}):
        w.set("talking", talk)
    return out


def alarm(w, c):
    """Blows in the open bring whoever would come: those who keep order here, if anybody does; else the kin and friends of whoever was struck; else somebody going by."""
    key, t = town(w)
    if not t or w.place(w.here)["indoor"]:
        return
    keep = [g for g, s in t.get("sorts", {}).items() if s.get("keeps_order")]
    ones = lambda gs: next((meet(w, x) for x in about(w) if x["sort"] in gs), None) or next((n for n in w.present() if is_one(n) and n["id"].split("_")[-2] in gs and n["id"] not in c.addressed), None)
    n, how = ones(keep), "comes over, fast."
    if not n:
        n, how = _kin(w, c), "comes running."
    if not n and not [x for x in w.present() if not is_one(x) and x["age"] >= 16 and x["id"] not in c.addressed]:
        n, how = ones(["folk"]), "comes over to see what it is."
    if n:
        c.addressed.append(n["id"])
        who = n["name"] if n["known_name"] else n["epithet"][:1].upper() + n["epithet"][1:]
        c.fact(f"{who} {how}")


def _kin(w, c):
    foe = next((n for i in c.addressed if (n := w.npc(i)) and not is_one(n)), None)
    if not foe:
        return None
    last = foe["name"].split()[-1]
    for n in w.all("SELECT * FROM npcs WHERE home IN (SELECT value FROM json_each(?)) AND id<>? AND place<>? AND age BETWEEN 16 AND 65 AND doing<>'dead' ORDER BY id", json.dumps(sorted(w.near(.3, w.here))), foe["id"], w.here):
        if n["place"] in w.near(.3, w.here) and not is_one(n) and (n["name"].split()[-1] == last or (w.val("SELECT trust FROM relations WHERE a=? AND b=?", n["id"], foe["id"]) or 0) >= 2):
            w.x("UPDATE npcs SET place=?,doing='come to see what the trouble is',held_until=? WHERE id=?", w.here, w.minute + 30, n["id"])
            return w.npc(n["id"])
    return None


# ------------------------------------------------------------ coming and going
def arrive(w):
    """At the start of every turn: a town is settled if it is new, and its caravans are in it or are not."""
    _found(w)
    key, t = town(w)
    if t:
        _caravans(w, key, t)


def _caravans(w, key, t):
    now, was = inside(w, key, t), t.get("in", [])
    if now == was:
        return
    for g in {*now, *was}:
        here = g in now
        at = t["sorts"][g]["where"][0]
        for n in w.all("SELECT id FROM npcs WHERE id LIKE 'crowd%' AND doing<>'dead'"):
            if n["id"].split("_")[-2] == g and n["id"].startswith(f"crowd_{at}_"):
                w.x("UPDATE npcs SET place=?,held_until=? WHERE id=?", at if here else GONE, 0 if here else 10 ** 12, n["id"])
        for nid, day in t["ranks"].get(g, {}).get("days", {}).items():  # never those whose days were written before
            w.x("UPDATE prices SET place=? WHERE seller=?", at if here else GONE, nid)
            if w.npc(nid)["doing"] != "dead":
                day_ = day if here else f"0 {GONE} gone"
                w.x("UPDATE npcs SET sched=?,rest_sched=?,place=?,doing=?,held_until=0 WHERE id=?", day_, day_, at if here else GONE, "seeing to the loads" if here else "gone", nid)
    t["in"] = now
    w.set("towns", {**w.get("towns", {}), key: t})


# ------------------------------------------------------------ those who lead them, once they are written (leaders.py)
def wanting(w, tried=lambda key, g: False):
    """What is still to be written of this town, as (its key, what), or None: first what sorts it has, then who leads each that has leaders. A caravan only while it is in."""
    key, t = town(w)
    if not t:
        return None
    if "sorts" not in t:
        return None if tried(key, "makeup") else (key, "makeup")
    now = inside(w, key, t)
    return next(((key, g) for g, s in t["sorts"].items() if s["led"] and g not in t["ranks"] and (not s.get("caravan") or g in now) and not tried(key, g)), None)


def taken_out(w, k, gone=()):
    w.set("towns", {key: {**{a: b for a, b in t.items() if t.get("packet") != k or a not in ("sorts", "packet", "in")}, "ranks": {g: x for g, x in t["ranks"].items() if x["packet"] != k}} for key, t in w.get("towns", {}).items()})
    if w.get("neighbours"):
        w.set("neighbours", [n for n in w.get("neighbours") if n not in gone])


def lines(w, npc):
    """What somebody who belongs to a group knows of it."""
    key, t = town(w, npc["home"]) if npc["home"] else (None, None)
    if not t:
        return []
    own = npc["id"].split("_")[-2] if is_one(npc) else None
    for g, s in t.get("sorts", {}).items():
        x = t["ranks"].get(g)
        rank = next((r for r, n in x["names"].items() if n == npc["name"]), None) if x else None
        if g != own and not rank and npc["name"] not in s["belong"]:
            continue
        if x:
            L = [f"You belong to {x['title']}. {', '.join(f'{n} is {r}' for r, n in x['names'].items())} there." + (f" You are the {rank}." if rank else ""), f"What you are all after: {x['wants']}", f"And: {x['against']}"]
            return L + ([f"What is said at the bottom of it: {x['grumble']}"] if not rank else [])
        if is_one(npc):
            return ["There is somebody over you, but you do not say who to a stranger: no name, no title, nothing of what they are like."] if s["led"] else [f"Nobody is over you: {s['settles']}"]
    return []
