"""The people a town is full of: guards, porters, hawkers, whoever is passing, and caravans that come and go. Those of one sort are much alike, and keep like hours.
Each of them is always the same person, with a face and a shift of their own, worked out and not kept. One who is spoken to becomes a person like any other, and stays one.
Every sort has its first, second and third. Those are written as everybody else of note is written, by the Round Table, once, the first time the player is in the town."""
import json
import math

from . import rules
from .db import in_hollin

# one, many, what they are called in a trade; their shifts; what they are seen doing; how they are; how they talk; what they want; how they look
SORTS = dict(
    guards=dict(one="guard", many="guards", slots=6, shifts=((6, 14), (14, 22), (22, 6)), rest=True, does=("standing at a post", "walking a slow round", "watching who goes by"),
        self="You keep watch for pay, and have done it long enough to be bored by it. You stop trouble when it is in front of you and write nothing down. You do as you are told by those over you, and send anything hard up to them.",
        voice="Short and flat. You ask people their business.", wants="A quiet shift, and to be paid on the day.", looks=("a heavy coat with a strip of cloth sewn round the arm", "a dented iron cap", "a quilted jack gone grey at the elbows")),
    porters=dict(one="porter", many="porters", slots=5, shifts=((6, 16), (7, 17), (8, 18)), rest=False, does=("carrying a load on a shoulder pad", "waiting to be hired", "stacking bales"),
        self="You carry things for other people by the load. You know what everything weighs and what everybody pays.", voice="Loud, quick and a little out of breath.", wants="The next load, and not a wet one.", looks=("a leather pad strapped on one shoulder", "a rope belt and bare arms", "a sack worn as a hood")),
    boatmen=dict(one="boat hand", many="boat hands", slots=5, shifts=((5, 14), (6, 16), (9, 19)), rest=False, does=("coiling line", "bailing", "scraping weed off a hull"),
        self="You work boats that belong to somebody else. You trust the water more than what people say about it.", voice="Slow, with an eye on the water.", wants="Your share, and a dry bed.", looks=("a tarred smock", "salt-cracked hands", "a knitted cap pulled low")),
    hawkers=dict(one="hawker", many="hawkers", slots=5, shifts=((7, 15), (9, 17), (11, 20)), rest=True, does=("calling out from behind a tray", "packing up and unpacking again", "arguing over a pitch"),
        self="You sell small things off a tray to people who had not meant to buy. You hear everything and pass most of it on.", voice="Friendly and fast, and always coming round to the tray.", wants="A better pitch than the one you have.", looks=("a tray on a strap", "a coat with a great many pockets", "a painted hat")),
    labourers=dict(one="labourer", many="labourers", slots=5, shifts=((6, 15), (7, 17), (7, 18)), rest=False, does=("shovelling", "mending what was mended last week", "sitting on a barrow"),
        self="You dig, haul and mend, by the day, wherever they send you.", voice="Dry. You grumble without heat.", wants="Steady work close to home.", looks=("mud to the knee", "a patched canvas jacket", "a scarf knotted at the neck")),
    caravaners=dict(one="caravaner", many="caravaners", slots=6, shifts=((6, 21), (7, 22), (5, 20)), rest=True, does=("seeing to the animals", "sitting among the loads", "mending harness"),
        self="You walk beside a caravan and sleep under a cart. You have been to a good many places and stayed in none of them, and you will be gone in a day or two.", voice="Easy with strangers, and vague about the road.", wants="To be off before the weather turns.", looks=("boots mended with three sorts of leather", "a long dust-coloured coat", "a wide hat tied on with string")),
    folk=dict(one="townsperson", many="people going by", slots=9, shifts=((7, 11), (9, 13), (12, 16), (15, 19), (17, 21)), rest=True, does=("going by with a basket", "talking to a neighbour", "waiting for somebody", "looking at the sky"),
        self="You live here and are on your way somewhere. You are civil for as long as it costs nothing.", voice="Ordinary and a little hurried.", wants="To get your errand done.", looks=("a plain brown coat", "a shawl and stout shoes", "sleeves rolled up")))
TRADES = ("porters", "boatmen", "hawkers", "labourers")
LED = ("guards", *TRADES, "caravaners")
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
    if not out:
        return
    key = next((q["id"] for q in out if q["id"] == p["id"]), out[0]["id"])
    r, wet = rules.rng(w, "town", key), any("water" in q["tags"] for q in out)
    trades = [t for t in TRADES if t != "boatmen" or wet]
    has = ["guards", *(sorted(r.sample(trades, 2)) if p["kind"] == "town" else [])]
    w.set("towns", {**w.get("towns", {}), key: dict(has=has, ranks={})})


def sorts(w, p):
    """Which sorts are to be met with out of doors in one place."""
    key, t = town(w, p["id"])
    if not t or p["indoor"]:
        return []
    r = rules.rng(w, "sorts", p["id"])
    out = [s for s in t["has"] if s == "guards" or r.random() < .6]
    if p["id"] == key and stay(w, key):
        out.append("caravaners")
    return out + ["folk"]


def stay(w, key):
    """The caravan that is in a town now, as (which of its two regular ones, the minute it leaves), or None. They come on some day of every nine or ten, and stop a day or two."""
    p = w.place(key)
    turn = rules.day(w.minute) // 9
    r = rules.rng(w, "caravan", key, turn)
    if r.random() > (.75 if p["kind"] == "town" else .4):
        return None
    comes = (turn * 9 + r.randint(0, 6)) * 1440 + r.randint(9, 15) * 60
    goes, which = (comes // 1440 + r.randint(1, 2)) * 1440 + 480, r.randint(1, 2)
    return (which, goes) if comes <= w.minute < goes else None


# ------------------------------------------------------------ who is about
def _who(w, p, sort, i, which=0):
    """Everything about one of them, which is the same whenever it is asked."""
    r, s = rules.rng(w, "crowd", which or p["id"], sort, i), SORTS[sort]
    a, b = s["shifts"][i % len(s["shifts"])]
    face, look = FACES[(r.randrange(16) + 5 * i) % 16], r.choice(s["looks"])
    return dict(id=f"crowd_{p['id']}_{sort}{which or ''}_{i}", ref=f"x{sort}{i}", sort=sort, a=a, b=b, doing=r.choice(s["does"]), face=face, look=look, age=r.randint(18, 60), pronouns=r.choice(("she/her", "he/him", "she/her", "he/him", "they/them")),
                trait=r.choice(TRAITS), first=r.randrange(len(FIRST)), last=r.randrange(len(LAST)), epithet=f"{'an' if face[0] in 'aeiou' and not face.startswith('one') else 'a'} {face} {s['one']}", coin=r.randint(10, 160), which=which)


def about(w, pid=None):
    """Those about in a place now who are not yet people the player has had to do with."""
    p = w.place(pid or w.here)
    if not p or p["indoor"] or w.get("crowd_off"):
        return []
    t, rest, out = rules.tod(w.minute) / 60, rules.is_rest(w.minute), []
    for sort in sorts(w, p):
        s = SORTS[sort]
        which = stay(w, p["id"])[0] if sort == "caravaners" else 0
        for i in range(s["slots"] if p["kind"] == "town" else (s["slots"] + 2) // 3):
            x = _who(w, p, sort, i, which)
            if (x["a"] <= t < x["b"] if x["a"] < x["b"] else t >= x["a"] or t < x["b"]) and (s["rest"] or not rest) and not w.npc(x["id"]):
                out.append(x)
    return out


def words(w):
    """[(how many of whom, doing what)], for the page and for the scene."""
    out = {}
    for x in about(w):
        out.setdefault(x["sort"], []).append(x)
    return [(f"{_count(len(v))} {SORTS[k]['one'] if len(v) == 1 and k != 'folk' else SORTS[k]['many']}", " or ".join(sorted({x["doing"] for x in v})[:2])) for k, v in out.items()]


def _count(n):
    return ("no", "one", "two", "three", "four", "five", "six")[n] if n < 7 else "several"


def refs(w):
    return [f"{x['ref']} = {x['epithet']}; {x['look']}" for x in about(w)][:14]


def person(w, ref):
    """One of them by their id on the page, or by what they are ('guard'), made into a person like any other. None if nobody of the sort is about."""
    ref = (ref or "").strip().lower().removeprefix("the ").removeprefix("a ")
    here = about(w) if ref else []
    x = next((x for x in here if x["ref"] == ref), None) or next((x for x in here if ref in (SORTS[x["sort"]]["one"], SORTS[x["sort"]]["many"], x["epithet"], x["epithet"].split(" ", 1)[1])), None)
    return meet(w, x) if x else None


def meet(w, x):
    from . import actions
    s, here = SORTS[x["sort"]], w.here
    taken = {n["name"].split()[0].lower() for n in w.all("SELECT name FROM npcs")}
    first = next((f for f in FIRST[x["first"]:] + FIRST[:x["first"]] if f.lower() not in taken), FIRST[x["first"]])
    away = "off_" + x["id"]  # wherever they are when they are not here, it is nowhere the player can follow
    sched = "; ".join(f"{h} {where}" for h, where in sorted(((x["a"], f"{here} {x['doing']}"), (x["b"], f"{away} elsewhere"))))
    w.x("INSERT INTO npcs(id,name,age,pronouns,trade,roles,home,look,epithet,persona,voice,wants,private,bounds,sched,rest_sched,variants,talk,is_local,coin,known_name,knows_player,place,doing) "
        "VALUES(?,?,?,?,?,'[]',?,?,?,?,?,?,'[]',?,?,?,'[]',4,0,?,0,0,?,?)",
        x["id"], f"{first} {LAST[x['last']]}", x["age"], x["pronouns"], s["one"], here, f"{x['face'].capitalize()}. {x['look'][0].upper() + x['look'][1:]}.", x["epithet"], f"{s['self']} {x['trait']} You owe a stranger nothing.", s["voice"], s["wants"],
        "You know your own work, the people you do it with, and what everybody hereabouts says. You know no secrets, and nothing of far places but what is said.", sched, sched if s["rest"] else f"0 {away} elsewhere", x["coin"], here, x["doing"])
    if x["sort"] == "guards":
        actions.make_item(w, "ash staff", "tool", [], "npc", x["id"], "right hand", "ash", x["id"])
    return w.npc(x["id"])


def is_one(n):
    return n["id"].startswith("crowd_")


def heed(w, folk, c):
    """Of those present, whoever has any call to answer. A guard the player spoke to an hour ago is a guard at a post again."""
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
    """Blows in the open bring whichever guard is near."""
    x = next((x for x in about(w) if x["sort"] == "guards"), None)
    n = meet(w, x) if x else next((n for n in w.present() if is_one(n) and n["trade"] == "guard" and n["id"] not in c.addressed), None)
    if n:
        c.addressed.append(n["id"])
        c.fact(f"{n['epithet'][:1].upper() + n['epithet'][1:]} comes over, fast.")


# ------------------------------------------------------------ coming and going
def arrive(w):
    """At the start of every turn: a town is settled if it is new, and its caravans are in it or are not."""
    _found(w)
    key, t = town(w)
    if t:
        _caravans(w, key, t)


def _caravans(w, key, t):
    now = stay(w, key)
    in_, changed = now[0] if now else 0, False
    if t.get("in", 0) != in_:
        for n in w.all("SELECT id FROM npcs WHERE substr(id,1,?)=? AND doing<>'dead'", len(f"crowd_{key}_caravaners"), f"crowd_{key}_caravaners"):
            here = n["id"].startswith(f"crowd_{key}_caravaners{in_}_")
            w.x("UPDATE npcs SET place=?,held_until=? WHERE id=?", key if here else GONE, 0 if here else 10 ** 12, n["id"])
        t["in"], changed = in_, True
    for which in (1, 2):
        g = t["ranks"].get(f"caravaners{which}")
        if not g or g.get("here", True) == (which == in_):
            continue
        here = g["here"] = which == in_
        for nid, days in g["days"].items():
            w.x("UPDATE prices SET place=? WHERE seller=?", key if here else GONE, nid)
            if w.npc(nid)["doing"] != "dead":
                w.x("UPDATE npcs SET sched=?,rest_sched=?,place=?,doing=?,held_until=0 WHERE id=?", *(days if here else [f"0 {GONE} gone"] * 2), key if here else GONE, "seeing to the loads" if here else "gone", nid)
        changed = True
    if changed:
        w.set("towns", {**w.get("towns", {}), key: t})


# ------------------------------------------------------------ those who lead them, once they are written (leaders.py)
def wanting(w, tried=lambda key, g: False):
    """The group of this town that still has nobody written to lead it, or None. The guards first, and a caravan only while it is in."""
    key, t = town(w)
    if not t:
        return None
    now = stay(w, key)
    return next(((key, g) for g in [*t["has"], *(["caravaners" + str(now[0])] if now else [])] if g not in t["ranks"] and not tried(key, g)), None)


def taken_out(w, k):
    w.set("towns", {key: {**t, "ranks": {g: x for g, x in t["ranks"].items() if x["packet"] != k}} for key, t in w.get("towns", {}).items()})


def lines(w, npc):
    """What somebody who belongs to a group knows of it."""
    key, t = town(w, npc["home"]) if npc["home"] else (None, None)
    if not t:
        return []
    sort = {s["one"]: k for k, s in SORTS.items()}.get(npc["trade"]) if is_one(npc) else None
    if sort == "caravaners":
        sort += npc["id"].split("_caravaners")[1][0]
    for g, x in t["ranks"].items():
        rank = next((r for r, n in x["names"].items() if n == npc["name"]), None)
        if g != sort and not rank:
            continue
        L = [f"You belong to {x['title']}. {', '.join(f'{n} is {r}' for r, n in x['names'].items())} there." + (f" You are the {rank}." if rank else ""), f"What you are all after: {x['wants']}", f"And: {x['against']}"]
        return L + ([f"What is said at the bottom of it: {x['grumble']}"] if not rank else [])
    if sort in LED or sort and sort[:-1] in LED:
        return ["There is somebody over you, but you do not say who to a stranger: no name, no title, nothing of what they are like."]
    return []
