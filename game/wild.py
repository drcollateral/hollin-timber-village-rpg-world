"""Hunting, trapping what can be eaten, and plants with a use. The beasts and plants are rows in the world, so that more can be added to it."""
import json
import math
import re

from . import bodies, craft, feats, gear, harm, land, life, manifest, rules, sim
from .db import in_hollin

J = json.loads
# id, name, size (1 hare, 2 fox, 3 deer, 4 boar), place tags, wary (difficulty of finding and nearing it), fierce (0 runs, 3 comes at you), weight in meals, skin, hours, known
BEASTS = [("hare", "hare", 1, ["open", "forest"], 11, 0, 3, "hare skin", [5, 21], 1), ("squirrel", "red squirrel", 1, ["forest"], 10, 0, 1, "squirrel skin", [7, 17], 1),
          ("pigeon", "woodpigeon", 1, ["forest", "open"], 10, 0, 1, "", [6, 19], 1), ("grouse", "grouse", 1, ["high", "open"], 12, 0, 2, "", [6, 19], 1), ("duck", "wild duck", 1, ["water", "bog"], 11, 0, 2, "", [5, 20], 1),
          ("fox", "fox", 2, ["forest", "open"], 14, 0, 2, "fox pelt", [17, 9], 1), ("roe", "roe deer", 3, ["forest"], 14, 0, 14, "deer hide", [5, 20], 1), ("boar", "wild boar", 4, ["forest", "dark"], 13, 3, 24, "boar hide", [16, 9], 1)]
# id, name, how it looks to somebody who does not know it, place tags, months, difficulty of finding it, use, power 1 to 3, known
PLANTS = [("moss", "bog moss", "a soft pale moss", ["bog", "water"], [], 8, "dressing", 1, 1), ("yarrow", "yarrow", "a feathery plant with a flat white head", ["open", "road"], [6, 7, 8, 9], 9, "staunch", 2, 1),
          ("nuts", "hazelnuts", "brown nuts", ["forest"], [8, 9, 10], 8, "food", 1, 1), ("bramble", "brambles", "black berries", ["forest", "road"], [8, 9], 8, "food", 1, 1)]
SIZE_DC = {1: 2, 2: 1, 3: 0, 4: 0}
COLD, FOUND = 360, 4         # minutes until tracks are no longer worth following; how much must be read before the animal itself is come upon
GOAL = dict(water="the water", cover="the thickest cover", grazing="where it feeds")
DOING = dict(water=("It was feeding in the shallows as it went.", "It had stood a long while in one place, resting."), cover=("It was nosing about for food and in no hurry.", "It had lain down here a while."),
             grazing=("It was feeding as it went, in no hurry.", "It had lain down here a while.", "It was moving steadily, without stopping."))
LIKE = {1: "a hare", 2: "a fox", 3: "a deer", 4: "a boar"}


def base(w):
    for b in BEASTS:
        w.x("INSERT OR IGNORE INTO beasts VALUES(?,?,?,?,?,?,?,?,?,?,'')", *b[:3], json.dumps(b[3]), *b[4:8], json.dumps(b[8]), b[9])
    for p in PLANTS:
        w.x("INSERT OR IGNORE INTO plants VALUES(?,?,?,?,?,?,?,?,?,'')", *p[:3], json.dumps(p[3]), json.dumps(p[4]), *p[5:])


def quarry(w):
    k = w.get("quarry")
    return k if k and k["place"] == w.here and w.minute - k["minute"] <= 60 else None


LANDS = dict(forest="the woods round", bog="the wet ground round", rock="the rocky ground round", high="the high ground round", water="the waterside by", low="the low ground round", open="the open ground round")


def outskirts(w):
    """The open country beside the village or town the player stands in. Where the world has none within half an hour it is put there, once, with the land's own tags.
    Hollin has its own woods, and a hamlet is so small that its fields are the place itself."""
    p = w.place(w.here)
    if p["indoor"] or p["kind"] not in ("village", "town") or in_hollin(p):
        return
    ways, far, todo = {}, {p["id"]: 0}, [p["id"]]
    for l in w.all("SELECT a,b,minutes FROM links WHERE minutes<=30 AND hidden_dc=0"):
        ways.setdefault(l["a"], []).append((l["b"], l["minutes"])); ways.setdefault(l["b"], []).append((l["a"], l["minutes"]))
    while todo:
        x = todo.pop()
        for y, m in ways.get(x, []):
            if far[x] + m <= 30 and far[x] + m < far.get(y, 99):
                q = w.place(y)
                if not q["indoor"] and q["kind"] not in ("hamlet", "village", "town", "road"):
                    return
                far[y] = far[x] + m
                todo.append(y)
    tags = [t for t in LANDS if t in p["tags"]] or ["open"]
    if not set(tags) - {"water", "low"}:
        tags.append("open")
    name, turn = f"{LANDS[tags[0]]} {p['name']}", rules.rng(w, "outskirts", p["id"]).random() * 2 * math.pi
    said = "Trees begin" if "forest" in tags else "The ground lies open"
    w.x("INSERT OR IGNORE INTO places(id,name,kind,x,y,vx,vy,known,visited,indoor,tags,description,details) VALUES(?,?,?,?,?,NULL,NULL,0,0,0,?,?,'[]')", f"{p['id']}_out", name, "woods" if "forest" in tags else "country",
        round(p["x"] + .7 * math.cos(turn), 2), round(p["y"] + .7 * math.sin(turn), 2), json.dumps(tags), f"{said} beyond the last houses of {p['name']}, and the way back is in plain sight.")
    w.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES(?,?,15,'path',1,0,?,?)", p["id"], f"{p['id']}_out", name, p["name"])


def _wild(w):
    p = w.place(w.here)
    return None if p["indoor"] or p["kind"] in ("village", "town") else p


def _awake(w, b):
    h, (a, z) = rules.tod(w.minute) // 60, J(b["hours"])
    return a <= h < z if a < z else h >= a or h < z


def _belongs(w, p):
    """Every animal that lives in country like this, whether or not any are about just now."""
    return life.game(w, p)


def sign(w):
    """What has been read of an animal's tracks here, while it is fresh enough to go on with."""
    s = w.get("sign")
    return s if s and s["place"] == w.here and w.minute - s["minute"] <= COLD else None


def hunt(w, a, c):
    """Find something, or creep nearer to what has been found, or follow what was wounded."""
    p, k = _wild(w), quarry(w)
    if not p:
        here = w.place(w.here)
        c.fact("There is nothing to hunt here." + ("" if here["indoor"] or here["kind"] not in ("village", "town") else " Game is out beyond the houses."))
    elif k:
        _creep(w, a, k, c)
    elif (w.get("trail") or {}).get("place") == w.here:
        _follow(w, w.get("trail"), c)
    else:
        _seek(w, a, p, c)


def habits(w, b):
    """What the player's trade is worth with this animal: a good deal to whoever caught it for a living, something to any hunter."""
    trade = w.get("trade", "")
    if set(gear.words(trade)) & set(gear.words(b["name"])) - {"wild", "red", "great", "little", "common", "black", "white", "grey"}:
        return 3
    return 1 if re.search(r"hunt|trapp|poach|fowl|gamekeep", trade) else 0


def way(w, a):
    """A way of hunting the player has worked out for themselves is a skill of its own. What it is worth here."""
    name = _way(a)
    return min(5, w.me.get("ways", {}).get(name, {}).get("level", 0)) + max(-2, min(2, a.way_helps)) if name else 0


def _way(a):
    return re.sub(r"[^a-z' -]", "", (a.way or "").lower()).strip()[:40]


def way_tried(w, a, r, spent, c):
    """It grows with use as any other skill does, and by how it went."""
    name = _way(a)
    if not name:
        return
    me, today = w.me, rules.day(w.minute)
    x = me.setdefault("ways", {}).setdefault(name, dict(level=0, hours=0, day=today, tries=[]))
    if x["day"] != today:
        x.update(day=today, tries=[])
    if x["level"] < craft.TOP:
        hours, x["tries"] = craft.learned(x["tries"], spent, r, r["dc"] >= me["skills"]["fieldcraft"] + 9)
        x["hours"] = round(x["hours"] + hours, 2)
        while x["level"] < craft.TOP and x["hours"] >= craft.NEED[x["level"]]:
            x["hours"] = round(x["hours"] - craft.NEED[x["level"]], 2)
            x["level"] += 1
            c.rolls.append(f"{name.capitalize()} is now {x['level']}: you are {craft.word(x['level'])}")
    w.set("player", me)


def _seek(w, a, p, c):
    """Look for an animal, or for what it has left behind. Every look tells something true, and what is told adds up until the animal itself is found."""
    before = c.minutes
    c.pass_time(max(20, min(a.minutes or 60, 360)))
    if c.seen.cut:
        return
    named = set(gear.words(a.detail or ""))
    pool = _belongs(w, p)
    fits = {b["id"]: len(named & set(gear.words(b["name"]))) + 2 * (life.last(b["name"]) in {life.last(x) for x in named}) for b in pool}
    best = max(fits.values(), default=0)  # what sort of animal it is counts for more than its colour or its size
    want = [b for b in pool if best and fits[b["id"]] == best]
    if named and not want and any(named & set(gear.words(b["name"])) for b in w.all("SELECT * FROM beasts WHERE known=1")):
        c.fact(f"You see no sign that any {a.detail} ever comes here.")
        return
    pool = want or pool
    if not pool:
        c.fact("You see no sign of anything worth following.")
        return
    about = [b for b in pool if _awake(w, b) and life.abroad(w, p, b)]
    s, r = sign(w), rules.rng(w, "game", w.here, w.minute)
    b = next((x for x in about if s and x["id"] == s["id"]), None)
    if not b:
        s = None
        w.set("sign", None)
        b = r.choices(about or pool, [(6 - x["size"]) * (1 + life.numbers(w, p, x)) ** 2 for x in about or pool])[0]
    knack, n = habits(w, b), life.numbers(w, p, b)
    got = c.roll("hunt", "fieldcraft", b["wary"] + min(5, w.get("taken", {}).get(w.here, 0) + int(life.fear(w, w.here, b["id"]))), "Reading the ground", knack + way(w, a) - (2 if w.get("weather")["rain"] > 1 else 0), spent=c.minutes - before)
    way_tried(w, a, got, c.minutes - before, c)
    read = 3 if got["ok"] and got["margin"] >= 5 else 2 if got["ok"] else 1
    what = f"a {b['name']}" if b["known"] else f"an animal you do not know, about the size of {LIKE[b['size']]}"
    if not about:
        _nothing_about(w, p, b, max(read, 2 if knack >= 3 else 1), what, c)
        return
    s = s or dict(place=w.here, id=b["id"], score=0, told=[])
    s["score"] += read + (n == 3) + (knack >= 3) + min(3, (c.minutes - before) // 90)
    s["minute"] = w.minute
    if s["score"] < FOUND:
        fixed = rules.rng(w, "sign", w.here, b["id"], rules.day(w.minute))
        compass, goal = fixed.choice(("north", "east", "south", "west")), land.wants(b)
        clues = [f"Tracks of {what}, not many hours old.", f"They head {compass}, towards {GOAL[goal]}.", fixed.choice(DOING[goal])]
        new = clues[len(s["told"]):len(s["told"]) + read]
        s["told"] += new
        w.set("sign", s)
        c.fact("You have not seen the animal itself. " + (" ".join(new) or "The trail is plain, and fresher the further you follow it."))
        return
    w.set("sign", None)
    paces = max(12, min(70, 55 - 4 * got["margin"] - r.randint(0, 8)))
    row, flock = life.of(w, w.here, b["id"]), life.together(w, p, b) - 1
    its, *edge = (bodies.born(w, b["id"], w.here, w.minute, *([i] if i else []), fed=row["fed"] if row else .65, tint=life.tinted(b)) for i in range(min(3, flock + 1)))
    w.set("quarry", dict(id=b["id"], name=b["name"], **its, size=b["size"], wary=b["wary"], fierce=b["fierce"], paces=paces, first=paces, alert=0, depth=0, place=w.here, minute=w.minute, **({"flock": flock, "edge": [its, *edge]} if flock else {})))
    feats.saw(w, c, "found", got, size=b["size"], wary=b["wary"], fierce=b["fierce"], paces=paces, new=not b["known"], numbers=n)
    if not b["known"]:
        w.x("UPDATE beasts SET known=1 WHERE id=?", b["id"])
    if flock:
        c.fact(f"You have come on {'two' if flock == 1 else f'a flock of about {flock + 1}' if flock > 12 else flock + 1} {life.plural(b['name'])}, the nearest about {paces} paces off. They have not noticed you.{_edge(w, b, paces, [its, *edge])}")
    else:
        c.fact(f"You have come on a {b['name']}, about {paces} paces off{', ' + look if (look := bodies.look(w, b, {**its, 'paces': paces})) else ''}. It has not noticed you.")
    if any(x[0]["id"] == b["id"] for x in life.nesting(w, p)):
        c.fact("They have nests here.")


def _edge(w, b, paces, them):
    """What tells the nearest ones of a flock from one another."""
    L = [look for x in them if (look := bodies.look(w, b, {**x, "paces": paces}))]
    return f" Among those at the near edge: {'; '.join(L)}." if L else ""


def _choose(w, b, k, said):
    """Going for another one of those at the edge of a flock: by what it looks like, or simply another."""
    words = set(gear.words(said or "")) - {"one", "of", "the", "its", "kind", "in", "a"}
    them = k.get("edge", [])
    if len(them) < 2 or not words:
        return
    fits = [(len(words & set(gear.words(bodies.look(w, b, {**x, "paces": min(k["paces"], bodies.NEAR)})))), x) for x in them]
    best = max(fits, key=lambda x: x[0])
    other = best[1] if best[0] else next((x for x in them if x["born"] != k["born"]), None) if words & {"another", "other", "different", "next"} else None
    if other:
        for x in ("s", "born", "fit", "hurt", "fed", "tint"):
            k.pop(x, None)
        k.update(other)


def _put_up(w, k, c, why=""):
    """All of a flock goes at once, and does not forget it. The first time or two they often come down again not far off."""
    b = w.one("SELECT * FROM beasts WHERE id=?", k["id"])
    bird, r = bool(b) and land.bird(b["name"], b["hide"]), rules.rng(w, "put up", k["id"], w.minute, w.get("rolls", 0))
    scared, they = life.fear(w, w.here, k["id"]), life.plural(k["name"])
    back = r.random() < (.65 if bird else .4) - .13 * scared
    life.disturb(w, w.here, k["id"], k["flock"] + 1, not back)
    if not back:
        w.set("quarry", None)
        c.fact(f"{why}The {they} {'go up all together' if bird else 'are all away at once'}, and are gone out of sight to the {r.choice(('north', 'south', 'east', 'west'))}.")
        return
    paces = min(130, k["paces"] + r.randint(35, 70))
    its = [bodies.born(w, k["id"], w.here, w.minute, "again", i, fed=(life.of(w, w.here, k["id"]) or {}).get("fed", .65), tint=life.tinted(b)) for i in range(min(3, k["flock"] + 1))]
    left = k["flock"]
    w.set("quarry", {**{x: k[x] for x in ("id", "name", "size", "wary", "fierce", "place")}, **its[0], "paces": paces, "first": paces, "alert": 1, "depth": 0, "minute": w.minute, **({"flock": left, "edge": its} if left else {})})
    c.fact(f"{why}The {they} {'go up all together, wheel round, and come down again' if bird else 'run, all together, and stop to look back'} about {paces} paces off. They are watchful now.")


def _nothing_about(w, p, b, read, what, c):
    """There is none here to find. The ground says so, and to whoever reads it well, why."""
    L = [f"You find only old tracks of {what}, days old, and nothing fresh."]
    if read >= 2:
        if not _awake(w, b):
            a = J(b["hours"])[0]
            L.append(f"It is not abroad at this hour; it comes out {'in the morning' if 4 <= a < 11 else 'in the middle of the day' if a < 15 else 'towards evening' if 11 <= a < 20 else 'at night'}.")
        elif land.wants(b) == "water" and life.numbers(w, p, b) < 2:
            L.append("It comes for standing water, and there is " + ("hardly any" if land.standing(w, p) == 1 else "none" if not land.standing(w, p) else "little to feed on in what there is") + " on this ground now.")
        else:
            L.append("None has come by today.")
    if read >= 3 and life.numbers(w, p, b) < 2:
        L.append("There are few of them on this ground as things stand.")
    c.fact(" ".join(L))


def seen(w, k):
    """What the player can see of the animal before them, from as far off as they are."""
    b = w.one("SELECT * FROM beasts WHERE id=?", k["id"])
    return bodies.look(w, b, k) if b else ""


def _creep(w, a, k, c):
    before = c.minutes
    if k.get("flock"):
        _choose(w, w.one("SELECT * FROM beasts WHERE id=?", k["id"]), k, a.detail)
    c.pass_time(10)
    wind = w.get("weather")["wind"]
    r = c.roll("creep", "fieldcraft", k["wary"] + eyes(k) - (1 if 2 <= wind <= 4 else 0), f"Creeping nearer to the {k['name']}", habits(w, k) + way(w, a), spent=c.minutes - before)
    way_tried(w, a, r, c.minutes - before, c)
    if r["ok"]:
        k["paces"] = max(3, int(k["paces"] * (.4 if r["margin"] >= 5 else .6)))
        new = seen(w, k) if k["paces"] <= bodies.NEAR and not k.get("looked") else ""
        k["looked"] = k["paces"] <= bodies.NEAR
        c.fact(f"You are about {k['paces']} paces from the {k['name']} now." + (f" It is {new}." if new else ""))
        feats.saw(w, c, "neared", r, size=k["size"], wary=k["wary"], fierce=k["fierce"], paces=k["paces"], first=k.get("first", k["paces"]), alert=k["alert"])
    else:
        startle(w, k, c, 2 if r["margin"] <= -5 else 1, f"The {k['name']} has its head up, and is listening.")
        return
    k["minute"] = w.minute
    w.set("quarry", k)


def eyes(k):
    """The more of them there are, the sooner one looks up."""
    return min(3, int(math.log2(k.get("flock", 0) + 1) / 2))


REACH = 6  # paces: the last rush, or a net or a pole at arm's length
HOLDS = (("net", 3), ("noose", 2), ("snare", 2), ("loop", 2), ("hook", 2), ("crook", 2))  # what helps to take hold of an animal, and by how much


def catch(w, a, c):
    """Take an animal alive. It is fieldcraft and knowing the animal, not a blow: the nearer and the calmer it is, the better."""
    from .actions import free_hand, into_hands, item, make_item
    k = quarry(w)
    if not k:
        c.fact("There is no animal in sight to take hold of.")
        return
    if k["size"] > 2:
        c.fact(f"The {k['name']} is far too big and strong to be held.")
        return
    if k["paces"] > REACH:
        c.fact(f"The {k['name']} is {k['paces']} paces off, too far to take hold of.")
        return
    it = item(w, a.weapon)
    help_ = next((n for x, n in HOLDS if it and x in gear.words(it["name"])), 0)
    if help_ and "hand" not in it["slot"]:
        got = into_hands(w, it, 1)
        it = w.one("SELECT * FROM items WHERE id=?", got) if got else None
        help_ = help_ if it and "hand" in it["slot"] else 0
    if not free_hand(w):
        c.fact(f"You have no hand free to hold the {k['name']} with.")
        return
    before = c.minutes
    c.pass_time(1)
    if help_:
        t = craft.quality(w, it)  # a poor net has holes in it
        help_ += 0 if t is None else max(-1, min(2, t - 2))
    dc = 9 + k["wary"] // 2 + (k["paces"] - 3) + 3 * k["alert"] - (2 if k["depth"] else 0)
    r = c.roll("catch", "fieldcraft", dc, f"Taking hold of the {k['name']}", habits(w, k) + way(w, a) + help_, spent=c.minutes - before)
    way_tried(w, a, r, c.minutes - before, c)
    if not r["ok"]:
        c.fact(f"The {k['name']} is out of your reach before you have hold of it.")
        if k["fierce"] >= 2:
            charge(w, k, c)
        else:
            startle(w, k, c, 2, "")
        return
    w.set("quarry", None)
    w.set("taken", {**w.get("taken", {}), w.here: w.get("taken", {}).get(w.here, 0) + k["size"]})
    iid = make_item(w, f"live {k['name']}", "animal", ["alive"], "place", w.here, "", notes="hurt" if k["depth"] else "")
    w.set("alive", {**w.get("alive", {}), str(iid): dict(id=k["id"], name=k["name"], depth=k["depth"], tip=k.get("tip", 0), **bodies.same(k))})
    got = into_hands(w, w.one("SELECT * FROM items WHERE id=?", iid))
    if not got:
        c.fact(f"You have hold of the {k['name']}, but you cannot carry it on top of all you have.")
        return
    life.taken(w, w.here, k["id"])
    c.became["q"] = f"i{got}"
    c.fact(f"You have the {k['name']}, alive, in your {w.val('SELECT slot FROM items WHERE id=?', got)}." + (f" It is {new}." if (new := seen(w, {**k, "paces": 0})) else ""))
    feats.saw(w, c, "caught", r, size=k["size"], wary=k["wary"], fierce=k["fierce"], paces=k["paces"], alert=k["alert"], tool=bool(help_), animal=k["name"])
    if k.get("flock"):
        _put_up(w, {**k, "flock": k["flock"] - 1}, c)
    if k["fierce"] >= 2 and not help_ and r["margin"] < 5:
        x = harm.add_wound(w, "player", 1, "edge")
        c.fact(f"It has bitten or clawed you: {harm.DEPTH[1]} to the {x['where']}.")


def dispatch(w, it, c):
    """Kill an animal that is held. It takes no luck."""
    k = w.get("alive", {}).get(str(it["id"])) or dict(id="", name=it["name"].removeprefix("live "), depth=0, tip=0)
    c.pass_time(1)
    w.x("UPDATE items SET name=?,kind='carcass',tags=?,notes='clean killed' WHERE id=?", f"dead {k['name']}", json.dumps(["carcass", "small"]), it["id"])
    w.set("carcass", {**w.get("carcass", {}), str(it["id"]): dict(id=k["id"], torn=False, tip=k["tip"], **bodies.same(k))})
    w.set("alive", {i: x for i, x in w.get("alive", {}).items() if i != str(it["id"])})
    c.fact(f"You kill the {k['name']}. It is quickly done.")


def loose(w, c):
    """A live animal that is neither held nor shut in anything does not wait about."""
    for it in w.all("SELECT * FROM items WHERE kind='animal' AND holder_type='place' AND inside=0 AND qty>0 AND owner IN ('','player')"):
        w.x("UPDATE items SET qty=0 WHERE id=?", it["id"])
        w.set("alive", {i: x for i, x in w.get("alive", {}).items() if i != str(it["id"])})
        if it["holder_id"] == w.here:
            c.fact(f"The {it['name'].removeprefix('live ')} is loose, and off and gone.")


LOUD = re.compile(r"\b(shout|yell|scream|holler|bellow|clap|whistl|bang|stamp|wav(e|es|ing)|jump|charg|run(s|ning)? at|throw)", re.I)


def noise(w, c, words, loud):
    """An animal in sight hears what is said and done as well as anybody does. words: what it looks like from outside; loud: whether it was said for others to hear."""
    k = quarry(w)
    if k and not k["depth"]:
        by = 2 if LOUD.search(words) and k["paces"] <= 150 else 1 if loud and k["paces"] <= 40 else 0
        if by:
            startle(w, k, c, by, f"The {k['name']} has heard you: its head is up.")


def startle(w, k, c, by, warn):
    k["alert"] += by
    k["minute"] = w.minute
    if k["alert"] >= 2 and k.get("flock") and not k["depth"]:
        _put_up(w, k, c)
    elif k["alert"] >= 2:
        w.set("quarry", None)
        life.disturb(w, w.here, k["id"], k.get("flock", 0) + 1, True)
        if k["depth"]:
            w.set("trail", dict(k))
            c.fact(f"The wounded {k['name']} is gone into cover, leaving blood behind it.")
        else:
            w.set("sign", dict(place=w.here, id=k["id"], score=1, told=[], minute=w.minute))
            c.fact(f"The {k['name']} is off and gone.")
    else:
        w.set("quarry", k)
        c.fact(warn if not k.get("flock") else f"One of the {life.plural(k['name'])} has its head up, and then another.")


def shoot(w, k, it, shot, c):
    """One attack on a beast. A small dart only kills small things, unless what is on its tip does the rest."""
    f = gear.FORMS.get(gear.of(w, it)["form"]) if it else None
    far = f and f["skill"] == "shooting"
    if not far and k["paces"] > 6:
        c.fact(f"The {k['name']} is {k['paces']} paces off, much too far to reach.")
        return
    c.pass_time(1)
    dc = harm.range_dc(w, it, k["paces"], SIZE_DC[k["size"]]) if far else 13 - (k["size"] > 2)
    r = c.roll("shoot", f["skill"] if f else "fighting", dc, f"Your {'shot' if far else 'blow'} at the {k['name']}", gear.q(w, it, "hit", 2) + (gear.q(w, shot, "hit", 2) if shot else 0) - (0 if f else 2), False)
    if it:
        gear.used(w, it)
        gear.dull(w, it, 5)
        broke = gear.wear(w, it, sum(r["dice"]))
        if broke:
            c.fact(broke)
    if not r["ok"]:
        c.fact(f"You miss the {k['name']}.")
        startle(w, k, c, 1 if far and gear.q(w, it, "quiet") >= 2 else 2, "It starts, looks about, and stays.")
        return
    force, how, cap = harm.bite(w, it, shot, r["margin"])
    depth = min(harm.depth_of(force), cap if k["size"] > 1 else 5)
    k["depth"] = max(k["depth"], depth)
    tip = gear.of(w, shot or it).get("tip") if (shot or it) else None
    if tip:
        k["tip"] = max(k.get("tip", 0), tip)
    dead = depth >= {1: 1, 2: 3, 3: 4, 4: 5}[k["size"]]
    seen = dict(size=k["size"], wary=k["wary"], fierce=k["fierce"], alert=k["alert"], depth=depth, killed=dead)
    if far:
        feats.saw(w, c, "shot", r, paces=k["paces"], **seen)
    elif not f or f["skill"] == "fighting":
        feats.saw(w, c, "struck", r, charging=bool(k.get("charging")), bare=not it, **seen)
    if dead:
        kill(w, k, depth, c, f"The {k['name']} drops where it stood.")
        return
    c.fact(f"You hit the {k['name']}: {harm.DEPTH[depth]}. It is not down.")
    if k["fierce"] >= 2:
        charge(w, k, c)
    else:
        startle(w, k, c, 2, "")


def charge(w, k, c):
    """Something big and hurt does not always run."""
    r = rules.roll(w, "charge", k["fierce"] + k["size"], 11 + (harm.guard(w, "player") or 0))
    c.fact(f"The {k['name']} comes at you.")
    k["paces"], k["minute"], k["charging"] = 3, w.minute, True
    w.set("quarry", k)
    if not r["ok"]:
        c.fact("You get out of its way, barely.")
        return
    depth = min(5, harm.depth_of(k["size"] - 2 + r["margin"] // 4))
    x = harm.add_wound(w, "player", depth, "edge")
    c.fact(f"It catches you: {harm.DEPTH[depth]} to the {x['where']}.")
    if depth == 5:
        harm.die(w, "player", f"of a wound from a {k['name']}", c.seen)


def _follow(w, k, c):
    before = c.minutes
    c.pass_time(40)
    if c.seen.cut:
        return
    w.set("trail", None)
    hours = (w.minute - k["minute"]) / 60
    r = c.roll("track", "fieldcraft", 14 - 2 * k["depth"] + int(hours) + (3 if w.get("weather")["rain"] else 0), f"Following the {k['name']}", spent=c.minutes - before)
    if not r["ok"]:
        c.fact("The blood thins out to a drop here and there, and then to nothing.")
        return
    feats.saw(w, c, "tracked", r, size=k["size"], depth=k["depth"], hours=hours)
    if k["depth"] + 2 * k.get("tip", 0) + (hours >= 1) >= k["size"] + 1:
        kill(w, k, k["depth"], c, f"You come on the {k['name']} lying dead.")
        return
    k.update(paces=20, alert=0, minute=w.minute)
    w.set("quarry", k)
    c.fact(f"You come up with the {k['name']} again, about 20 paces off, hurt but on its feet.")


def kill(w, k, depth, c, line):
    from .actions import make_item
    w.set("quarry", None)
    taken = w.get("taken", {})
    taken[w.here] = taken.get(w.here, 0) + k["size"]
    w.set("taken", taken)
    iid = make_item(w, f"dead {k['name']}", "carcass", ["carcass"] + ["small"] * (k["size"] <= 2), "place", w.here, "", notes=f"{'badly torn' if depth >= 4 and k['size'] < 3 else 'clean killed' if depth <= 2 else 'killed'}")
    w.set("carcass", {**w.get("carcass", {}), str(iid): dict(id=k["id"], torn=depth >= 4 and k["size"] < 3, tip=k.get("tip", 0), **(bodies.same(k) if "s" in k else bodies.born(w, k["id"], w.here, w.minute)))})
    c.fact(line)
    life.taken(w, w.here, k["id"])
    if k.get("flock") and not k.get("charging"):
        _put_up(w, {**k, "flock": k["flock"] - 1}, c)


CUT_UP = {"cut", "joint", "piece", "meat", "quarter", "carve"}


def whole(w, it):
    """The kind of bird that a plucked one is, or None. It goes by the name, so that one from a shop is as good as the player's own."""
    if not it or it["kind"] != "food" or not it["name"].startswith("plucked "):
        return None
    name = it["name"].removeprefix("plucked ")
    return w.one("SELECT * FROM beasts WHERE lower(name) IN (?,?) ORDER BY id", name, name.removesuffix("s")) or dict(id="", name=name, size=1, meat=2, hide="")


def bundles(size, r, torn):
    """How many bundles of feathers fit to use a bird gives. A small one gives one if it is plucked well enough. One the size of a goose gives one, or two if it is done very well."""
    if size == 1:
        return int(r["ok"] and not torn)
    return max(0, size - 1 + (r["margin"] >= 5) - (r["margin"] <= -5) - bool(torn))


def pluck(w, it, k, b, c):
    """A bird is plucked and gutted, and is one whole bird still, skin and all."""
    from .actions import into_hands, make_item
    c.pass_time(15 * b["size"] ** 2, "work")
    r = c.roll("butcher", "fieldcraft", 9 + b["size"], f"Plucking the {b['name']}", 0, False)
    fair, s, off = not k["torn"] and r["margin"] > -5, bodies.own(w, it, k), k.get("off", [])
    w.x("UPDATE items SET name=?,kind='food',tags=?,notes=? WHERE id=?", f"plucked {b['name']}", json.dumps(["food", "raw"] + (["tainted"] if k["tip"] else [])),
        "whole, gutted, " + ("the skin clean and unbroken" if fair and r["margin"] >= 5 else "the skin on" if fair else "the skin torn") + f"; about {bodies.pounds(max(1, b['meat']), s)} pounds" + (f"; {' and '.join(off)} taken off" if off else ""), it["id"])
    w.set("body", {**w.get("body", {}), str(it["id"]): {**bodies.same(k), "s": s, "off": off, "torn": k["torn"]}})
    w.set("carcass", {i: x for i, x in w.get("carcass", {}).items() if i != str(it["id"])})
    n = bundles(b["size"], r, k["torn"])
    if n and b["size"] > 1:
        n = max(1, n + (s >= .6) - (s <= -.6))
    if n:
        f = make_item(w, f"bundle of {b['name']} feathers", "material", ["feathers"], "place", w.here, "", notes=bodies.feather_note(b, s) + (f"; {bodies.colour(k)}" if bodies.colour(k) else ""))
        bodies.grade(w, f, bodies.plumage(w, k, "feathers", k.get("born", it["id"])))
        w.x("UPDATE items SET qty=? WHERE id=?", n, f)
        into_hands(w, w.one("SELECT * FROM items WHERE id=?", f), n)
    c.fact(f"The {b['name']} is plucked and gutted, and is one whole bird still{'' if fair else ', though the skin is torn'}. " +
           (f"Its feathers make {'a bundle' if n == 1 else f'{n} bundles'}." if n else "The feathers are too few or too spoiled to be worth keeping."))


def joint(w, it, b, c):
    """A plucked bird taken apart: the meat for the pot, and everything that was under it."""
    from .actions import make_item
    c.pass_time(10 * b["size"], "work")
    rec = w.get("body", {}).get(str(it["id"])) or {}
    s, off = bodies.own(w, it, rec), list(rec.get("off", []))
    n = bodies.meals(b["meat"], s)
    m = make_item(w, f"raw {b['name']}", "food", json.loads(it["tags"]), "place", w.here, "", notes=f"raw meat, about {bodies.pounds(max(1, b['meat']), s)} pounds in all")
    w.x("UPDATE items SET qty=? WHERE id=?", n, m)
    key = f"{it['id']}:{it['qty']:g}"
    key = rec.get("born", key)
    rest = bodies.skeleton(w, b, s, key, rec.get("bones"), its=rec) + bodies.fat(w, b, s) + bodies.ends(w, b, s, off, key, rec=rec)
    w.x("UPDATE items SET qty=qty-1 WHERE id=?", it["id"])
    c.fact(f"The {b['name']} is cut up: about {n} meal{'s' if n > 1 else ''} of meat." + (f" Put by with it: {', '.join(rest)}." if rest else ""))


def trim(w, it, b, want, c):
    """The bill or the feet taken off a dead bird, which stays whole otherwise."""
    from .actions import move_item
    c.pass_time(5)
    if it["qty"] > 1:  # one bird out of several
        it = w.one("SELECT * FROM items WHERE id=?", move_item(w, it, it["holder_type"], it["holder_id"], it["slot"], 1, it["inside"]))
    key = "body" if it["kind"] == "food" else "carcass"
    rec = w.get(key, {}).get(str(it["id"])) or {}
    s, off = bodies.own(w, it, rec), list(rec.get("off", []))
    got = bodies.ends(w, b, s, off, rec.get("born", f"{it['id']}:{it['qty']:g}"), want, rec)
    if not got:
        c.fact(f"The {it['name']} has none left on it.")
        return
    w.set(key, {**w.get(key, {}), str(it["id"]): {**rec, "s": s, "off": off}})
    w.x("UPDATE items SET notes=? WHERE id=?", re.sub(r"; [a-z ]*taken off", "", it["notes"] or "") + f"; {' and '.join(off)} taken off", it["id"])
    c.fact(f"You take off {' and '.join(got)}. The {b['name']} is whole otherwise.")


def butcher(w, it, c, how=""):
    from .actions import into_hands, make_item, reach_tags
    k, how = w.get("carcass", {}).get(str(it["id"])) if it else None, set(gear.words(how or ""))
    plucked = whole(w, it)
    ends = [p for p, x in (("bill", bodies.BILL), ("feet", bodies.FEET)) if how & x]
    apart = how & (CUT_UP | bodies.WHOLE_THING) - ({"cut"} if ends else set())  # to cut off the feet is not to cut it up
    if plucked and reach_tags(w) & {"cut", "carve"}:
        if ends and not apart:
            trim(w, it, plucked, ends, c)
        elif apart:
            joint(w, it, plucked, c)
        else:  # it is worth most whole, so it is never cut up by mistake
            c.fact(f"The {it['name']} is plucked and gutted already, and whole. It is not cut up unless you say so.")
        return
    if not k:
        c.fact("You have no knife to do it with." if plucked else "There is nothing here to skin or cut up.")
        return
    if not reach_tags(w) & {"cut", "carve"}:
        c.fact("You have no knife to do it with.")
        return
    b = w.one("SELECT * FROM beasts WHERE id=?", k["id"])
    if land.bird(b["name"], b["hide"]) and ends and not apart and not how & {"pluck", "skin", "flay"}:
        trim(w, it, b, ends, c)
        return
    if land.bird(b["name"], b["hide"]) and not how & {"skin", "flay"}:
        pluck(w, it, k, b, c)
        if apart:
            joint(w, w.one("SELECT * FROM items WHERE id=?", it["id"]), b, c)
        return
    c.pass_time(15 * b["size"] ** 2, "work")
    r = c.roll("butcher", "fieldcraft", 9 + b["size"], f"Dressing the {b['name']}", 0, False)
    if r["ok"]:
        feats.saw(w, c, "dressed", r, size=b["size"])
    s = bodies.own(w, it, k)
    meals = max(1, round(bodies.meals(b["meat"], s) * (1 if r["ok"] else .6)))
    m = make_item(w, f"raw {b['name']}", "food", ["food", "raw"] + (["tainted"] if k["tip"] else []), "place", w.here, "", notes=f"raw meat, about {bodies.pounds(meals, 0)} pounds in all")
    w.x("UPDATE items SET qty=?,holder_id=? WHERE id=?", meals, w.here, m)
    bird, off = land.bird(b["name"], b["hide"]), list(k.get("off", []))
    rest = bodies.skeleton(w, b, s, k.get("born", it["id"]), its=k) + bodies.fat(w, b, s) + (bodies.ends(w, b, s, off, k.get("born", it["id"]), rec=k) if bird else [])
    if b["hide"]:
        good = "spoiled" if k["torn"] or r["margin"] <= -5 else "clean" if r["margin"] >= 5 else ""
        skin = make_item(w, f"{good} {b['hide']}".strip(), "material", ["skin"], "place", w.here, "", notes=bodies.hide_note(b, s))
        t = bodies.plumage(w, k, "hide", k.get("born", it["id"]))
        bodies.grade(w, skin, 0 if good == "spoiled" else t + (good == "clean" and t < 4))
        into_hands(w, w.one("SELECT * FROM items WHERE id=?", skin))
    w.x("UPDATE items SET qty=0 WHERE id=?", it["id"])
    c.fact(f"The {b['name']} is dressed: about {meals} meal{'s' if meals > 1 else ''} of meat" + (f" and the {b['hide']}{', which is ' + ('spoiled' if good == 'spoiled' else 'clean and whole') if good else ''}." if b["hide"] else ".") + (f" Put by with it: {', '.join(rest)}." if rest else ""))


def cook(w, it, c):
    from .actions import into_hands, make_item, reach_tags
    bird = whole(w, it)
    if not it or "raw" not in J(it["tags"]) and not bird:
        c.fact("There is nothing raw here to cook.")
    elif not reach_tags(w) & {"fire", "flame"} and not {"home", "warm"} & set(w.place(w.here)["tags"]):
        c.fact("There is no fire here to cook on.")
    else:
        n = used = min(it["qty"], 8)
        if bird:  # one whole bird at a time
            rec = w.get("body", {}).get(str(it["id"])) or {}
            size = bodies.own(w, it, rec)
            used, n = 1, bodies.meals(bird["meat"], size)
        start = c.minutes
        c.pass_time(60 if bird else 40)
        r = c.roll("cook", "cooking", 9 + bool(bird), f"Cooking the {it['name'].removeprefix('raw ')}", 0, False)
        t = craft.tier(w.me["skills"]["cooking"], sum(r["dice"]), r["margin"], False)
        c.rolls[-1] += f": {craft.TIERS[t]}"
        craft.bench_hours(w, (c.minutes - start) / 60, 9 + bool(bird), c, r, "cooking")
        lost = int(t == 0 and n > 1)  # burnt past eating
        n -= lost
        feats.saw(w, c, "cooked", r, tier=t, meals=n, whole=bool(bird))
        tags = [t for t in J(it["tags"]) if t != "raw"] + ["hot"]
        m = make_item(w, f"cooked {bird['name']}" if bird else it["name"].replace("raw ", "cooked "), "food", tags, "place", w.here, "", notes="cooked meat")
        w.x("UPDATE items SET qty=? WHERE id=?", n, m)
        bodies.grade(w, m, t)
        w.x("UPDATE items SET qty=qty-? WHERE id=?", used, it["id"])
        into_hands(w, w.one("SELECT * FROM items WHERE id=?", m), n)
        rest, key = [], f"{it['id']}:{it['qty']:g}"
        if bird and bird["id"]:
            rest = bodies.skeleton(w, bird, size, rec.get("born", key), rec.get("bones"), cooked=True, its=rec) + bodies.ends(w, bird, size, list(rec.get("off", [])), rec.get("born", key), rec=rec)
        c.fact(f"You cook {n:g} meal{'s' if n > 1 else ''} of it. It is {craft.TIERS[t]} cooking." + (" Some of it is burnt past eating." if lost else "") + (f" Put by from it: {', '.join(rest)}." if rest else ""))


# ------------------------------------------------------------ plants
def gather(w, a, c):
    from .actions import into_hands, make_item
    p = w.place(w.here)
    if life.EGGY & set(re.findall(r"[a-z]+", (a.detail or "").lower())) and not p["indoor"]:
        life.arrive(w)
        life.eggs(w, p, set(re.findall(r"[a-z]+", a.detail.lower())), a.minutes or 60, c)
        return
    settled = p["kind"] in ("village", "town")  # what grows round about is trodden out here: only what is written down for this very place
    if p["indoor"] or settled and not w.val("SELECT 1 FROM plants WHERE area=?", p["id"]):
        c.fact("Nothing grows here that is worth picking.")
        return
    c.pass_time(max(30, min(a.minutes or 45, 240)))
    if c.seen.cut:
        return
    m, near = rules.date(w, w.minute)[0] + 1, w.near(30, p["id"])
    here = [x for x in w.all("SELECT * FROM plants") if set(J(x["tags"])) & set(p["tags"]) and (not J(x["months"]) or m in J(x["months"])) and (x["area"] == p["id"] if settled else not x["area"] or x["area"] in near)]
    want = [x for x in here if a.detail and set(gear.words(a.detail)) & set(gear.words(x["name"] if x["known"] else x["looks"]))]
    if a.detail and not want and any(set(gear.words(a.detail)) & set(gear.words(x["name"])) for x in w.all("SELECT * FROM plants WHERE known=1")):
        c.fact(f"You find no {a.detail} here.")
        return
    pool = want or here
    if not pool:
        c.fact("You find nothing you would know what to do with.")
        return
    r = rules.rng(w, "gather", w.here, w.minute)
    x = r.choice(pool)
    got = c.roll("gather", "fieldcraft", x["dc"], "Looking for plants")
    if not got["ok"]:
        c.fact("You look for a good while and come back with nothing.")
        return
    n = 1 + max(0, got["margin"]) // 4
    feats.saw(w, c, "gathered", got, count=n, new=not x["known"])
    name = x["name"] if x["known"] else x["looks"]
    i = make_item(w, name, "food" if x["known"] and x["use"] == "food" else "remedy", ["food", "plant"] if x["known"] and x["use"] == "food" else ["plant"], "place", w.here, "", notes="" if x["known"] else "you do not know what this is")
    w.x("UPDATE items SET qty=? WHERE id=?", n, i)
    w.set("plant", {**w.get("plant", {}), str(i): x["id"]})
    it = w.one("SELECT * FROM items WHERE id=?", i)
    into_hands(w, it, n)
    c.fact(f"You gather {manifest.qty(it)}." + ("" if x["known"] else " You do not know what it is, or what it does."))


def plant_of(w, it):
    pid = w.get("plant", {}).get(str(it["id"])) if it else None
    if pid:
        return w.one("SELECT * FROM plants WHERE id=?", pid)
    return w.one("SELECT * FROM plants WHERE lower(name)=lower(?)", it["name"]) if it else None


def learn_plant(w, x):
    """Once somebody knows a plant they know it wherever they see it."""
    w.x("UPDATE plants SET known=1 WHERE id=?", x["id"])
    for i, pid in w.get("plant", {}).items():
        if pid == x["id"]:
            w.x("UPDATE items SET name=?,notes='' WHERE id=?", x["name"], int(i))


def remedy(w, it):
    """What a thing adds when it is bound on a wound, and whether it does harm."""
    if not it:
        return -1, 0
    x = plant_of(w, it)
    if x:
        return (x["power"], 0) if x["use"] in ("dressing", "staunch", "clean") else (-1, x["power"] if x["use"] == "poison" else 0)
    tags = set(J(it["tags"]))
    return (2 if "salve" in tags else 1 if tags & {"spirit", "hemp", "warm"} else -1), 0


def eat_effect(w, it, c):
    """Things with a use besides filling you."""
    x, tags = plant_of(w, it), set(J(it["tags"]))
    if x and x["use"] == "poison":
        harm.add_poison(w, "player", x["power"])
    elif (x and x["use"] == "fever") or "pain" in tags:
        b = harm.load(w, "player")
        b["fever"] -= 10 * (x["power"] if x else 1)
        harm.store(w, "player", b)
    if "tainted" in tags or ("raw" in tags and rules.rng(w, "raw", w.minute).random() < .35):
        harm.add_poison(w, "player", 1)


def coat(w, poison, it, c):
    from . import actions
    x = plant_of(w, poison)
    if not x or not it or not gear.FORMS.get(gear.form_of(it["name"]), dict(how=""))["how"] == "edge":
        c.fact("That cannot be done.")
        return
    c.pass_time(15, "work")
    if it["qty"] > 3:  # one lot does three points
        it = w.one("SELECT * FROM items WHERE id=?", actions.move_item(w, it, it["holder_type"], it["holder_id"], it["slot"], 3))
    r = c.roll("coat", "fieldcraft", 10 + x["power"], f"Putting {poison['name']} on the {it['name']}", 0)
    w.x("UPDATE items SET qty=qty-1 WHERE id=?", poison["id"])
    if r["ok"]:
        g = gear.of(w, it)
        g["tip"] = x["power"] if x["use"] == "poison" else 0
        gear.put(w, it["id"], g)
        c.fact(f"The {it['name']} {'are' if it['qty'] > 1 else 'is'} smeared with it, and drying.")
    else:
        c.fact("It runs off and will not hold.")
    if sum(r["dice"]) <= 4:
        c.fact("You have nicked your own finger doing it.")
        if x["use"] == "poison":
            harm.add_poison(w, "player", x["power"])


USE = dict(dressing="good for packing a wound", staunch="which stops bleeding", clean="which keeps a wound clean", fever="which brings a fever down", poison="which is poison", food="good to eat", none="of no use to anybody")


def knows_plants(npc):
    return "herbs" in npc["roles"] or any(x in npc["trade"].lower() for x in ("herb", "heal", "forag", "hunt", "trap", "midwife", "leech", "shepherd", "charcoal"))
