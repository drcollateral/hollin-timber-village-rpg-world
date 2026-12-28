"""Hunting, trapping what can be eaten, and plants with a use. The beasts and plants are rows in the world, so that more can be added to it."""
import json
import math

from . import gear, harm, manifest, rules, sim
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


def _lives_here(w, p):
    h, near = rules.tod(w.minute) // 60, w.near(30, p["id"])
    out = []
    for b in w.all("SELECT * FROM beasts"):
        a, z = J(b["hours"])
        if set(J(b["tags"])) & set(p["tags"]) and (a <= h < z if a < z else h >= a or h < z) and (not b["area"] or b["area"] in near):
            out.append(b)
    return out


def hunt(w, a, c):
    """Find something, or creep nearer to what has been found, or follow what was wounded."""
    p, k = _wild(w), quarry(w)
    if not p:
        here = w.place(w.here)
        c.fact("There is nothing to hunt here." + ("" if here["indoor"] or here["kind"] not in ("village", "town") else " Game is out beyond the houses."))
    elif k:
        _creep(w, k, c)
    elif (w.get("trail") or {}).get("place") == w.here:
        _follow(w, w.get("trail"), c)
    else:
        _seek(w, a, p, c)


def _seek(w, a, p, c):
    before = c.minutes
    c.pass_time(max(60, min(a.minutes or 90, 360)))
    if c.seen.cut:
        return
    here = _lives_here(w, p)
    want = [b for b in here if a.detail and set(gear.words(a.detail)) & set(gear.words(b["name"]))]
    if a.detail and not want and any(set(gear.words(a.detail)) & set(gear.words(b["name"])) for b in w.all("SELECT * FROM beasts WHERE known=1")):
        c.fact(f"You see no sign of any {a.detail} here at this hour.")
        return
    pool = want or here
    if not pool:
        c.fact("You see no sign of anything worth following.")
        return
    r = rules.rng(w, "game", w.here, w.minute)
    b = r.choices(pool, [6 - x["size"] for x in pool])[0]
    taken = w.get("taken", {}).get(w.here, 0)
    longer = min(3, (c.minutes - before) // 90)
    got = c.roll("hunt", "woodcraft", b["wary"] + min(5, taken), "Finding game", longer - (2 if w.get("weather")["rain"] > 1 else 0))
    if not got["ok"]:
        c.fact("You find old tracks and droppings, and nothing that made them.")
        return
    paces = max(12, 55 - 4 * got["margin"] - r.randint(0, 8))
    w.set("quarry", dict(id=b["id"], name=b["name"], size=b["size"], wary=b["wary"], fierce=b["fierce"], paces=paces, alert=0, depth=0, place=w.here, minute=w.minute))
    if not b["known"]:
        w.x("UPDATE beasts SET known=1 WHERE id=?", b["id"])
    c.fact(f"You have come on a {b['name']}, about {paces} paces off. It has not noticed you.")


def _creep(w, k, c):
    c.pass_time(10)
    wind = w.get("weather")["wind"]
    r = c.roll("creep", "woodcraft", k["wary"] - (1 if 2 <= wind <= 4 else 0), f"Creeping nearer to the {k['name']}")
    if r["ok"]:
        k["paces"] = max(3, int(k["paces"] * (.4 if r["margin"] >= 5 else .6)))
        c.fact(f"You are about {k['paces']} paces from the {k['name']} now.")
    else:
        startle(w, k, c, 2 if r["margin"] <= -5 else 1, f"The {k['name']} has its head up, and is listening.")
        return
    k["minute"] = w.minute
    w.set("quarry", k)


def startle(w, k, c, by, warn):
    k["alert"] += by
    k["minute"] = w.minute
    if k["alert"] >= 2:
        w.set("quarry", None)
        if k["depth"]:
            w.set("trail", dict(k))
            c.fact(f"The wounded {k['name']} is gone into cover, leaving blood behind it.")
        else:
            c.fact(f"The {k['name']} is off and gone.")
    else:
        w.set("quarry", k)
        c.fact(warn)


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
    if depth >= {1: 1, 2: 3, 3: 4, 4: 5}[k["size"]]:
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
    c.pass_time(40)
    if c.seen.cut:
        return
    w.set("trail", None)
    hours = (w.minute - k["minute"]) / 60
    r = c.roll("track", "woodcraft", 14 - 2 * k["depth"] + int(hours) + (3 if w.get("weather")["rain"] else 0), f"Following the {k['name']}")
    if not r["ok"]:
        c.fact("The blood thins out to a drop here and there, and then to nothing.")
        return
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
    iid = make_item(w, f"dead {k['name']}", "carcass", ["carcass"], "place", w.here, "", notes=f"{'badly torn' if depth >= 4 and k['size'] < 3 else 'clean killed' if depth <= 2 else 'killed'}")
    w.set("carcass", {**w.get("carcass", {}), str(iid): dict(id=k["id"], torn=depth >= 4 and k["size"] < 3, tip=k.get("tip", 0))})
    c.fact(line)


def butcher(w, it, c):
    from .actions import into_hands, make_item, reach_tags
    k = w.get("carcass", {}).get(str(it["id"])) if it else None
    if not k:
        c.fact("There is nothing here to skin or cut up.")
        return
    if not reach_tags(w) & {"cut", "carve"}:
        c.fact("You have no knife to do it with.")
        return
    b = w.one("SELECT * FROM beasts WHERE id=?", k["id"])
    c.pass_time(15 * b["size"] ** 2, "work")
    r = c.roll("butcher", "woodcraft", 9 + b["size"], f"Dressing the {b['name']}", 0, False)
    meals = max(1, round(b["meat"] * (1 if r["ok"] else .6)))
    m = make_item(w, f"raw {b['name']}", "food", ["food", "raw"] + (["tainted"] if k["tip"] else []), "place", w.here, "", notes="raw meat")
    w.x("UPDATE items SET qty=?,holder_id=? WHERE id=?", meals, w.here, m)
    if b["hide"]:
        good = "spoiled" if k["torn"] or r["margin"] <= -5 else "clean" if r["margin"] >= 5 else ""
        into_hands(w, w.one("SELECT * FROM items WHERE id=?", make_item(w, f"{good} {b['hide']}".strip(), "material", ["skin"], "place", w.here, "", notes="a raw skin")))
    w.x("UPDATE items SET qty=0 WHERE id=?", it["id"])
    c.fact(f"The {b['name']} is dressed: about {meals} meal{'s' if meals > 1 else ''} of meat" + (f" and the {b['hide']}{', which is ' + ('spoiled' if good == 'spoiled' else 'clean and whole') if good else ''}." if b["hide"] else "."))


def cook(w, it, c):
    from .actions import into_hands, make_item, reach_tags
    if not it or "raw" not in J(it["tags"]):
        c.fact("There is nothing raw here to cook.")
    elif not reach_tags(w) & {"fire", "flame"} and not {"home", "warm"} & set(w.place(w.here)["tags"]):
        c.fact("There is no fire here to cook on.")
    else:
        n = min(it["qty"], 8)
        c.pass_time(40)
        tags = [t for t in J(it["tags"]) if t != "raw"] + ["hot"]
        m = make_item(w, it["name"].replace("raw ", "cooked "), "food", tags, "place", w.here, "", notes="cooked meat")
        w.x("UPDATE items SET qty=? WHERE id=?", n, m)
        w.x("UPDATE items SET qty=qty-? WHERE id=?", n, it["id"])
        into_hands(w, w.one("SELECT * FROM items WHERE id=?", m), n)
        c.fact(f"You cook {n:g} meal{'s' if n > 1 else ''} of it.")


# ------------------------------------------------------------ plants
def gather(w, a, c):
    from .actions import into_hands, make_item
    p = w.place(w.here)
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
    got = c.roll("gather", "woodcraft", x["dc"], "Looking for plants")
    if not got["ok"]:
        c.fact("You look for a good while and come back with nothing.")
        return
    n = 1 + max(0, got["margin"]) // 4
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
    r = c.roll("coat", "woodcraft", 10 + x["power"], f"Putting {poison['name']} on the {it['name']}", 0)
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
