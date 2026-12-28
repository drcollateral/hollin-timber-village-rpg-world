"""Wounds, blood, poison, fever, fighting and dying. The same rules for the player and for everybody else.

One attack is one roll: 2d10 + skill + the weapon's aim, against 11 + the other's guard. How far it beats that, and how hard the weapon
bites, decide the depth of the wound: 1 a graze, 2 a wound, 3 deep, 4 mortal unless it is tended soon, 5 dead at once."""
import json

from . import gear, rules, sim, social, vectors
from .db import asleep

DEPTH = ("", "a graze", "a wound", "a deep wound", "a terrible wound", "a killing wound")
BRUISE = ("", "a knock", "a bad bruise", "something cracked", "something broken inside", "a killing blow")
BLEED = (0, 0, 1, 5, 15, 40)        # blood lost in ten minutes, out of 100
HEAL = (0, 2, 8, 24, 60, 60)        # days
AIMED = dict(face="head", head="head", skull="head", jaw="head", neck="head", throat="head", hand="hand", fingers="hand", wrist="hand", arm="arm", leg="leg", knee="leg", foot="leg", belly="belly", stomach="belly", gut="belly", chest="chest", heart="chest", back="back", side="side", ribs="side", shoulder="shoulder")
WHERE = ("arm", "arm", "leg", "leg", "side", "shoulder", "hand", "chest", "back", "belly", "head")
FAINT, DEAD = 60, 100


def load(w, who):
    d = w.me if who == "player" else w.get("hurt", {}).get(who, {})
    return dict(wounds=[dict(x) for x in d.get("wounds", [])], blood=d.get("blood", 0), poison=list(d.get("poison", [])), fever=d.get("fever", 0))


def store(w, who, b):
    b = {**b, "blood": round(max(0, min(DEAD, b["blood"])), 2), "fever": round(max(0, min(100, b["fever"])), 1)}
    if who == "player":
        w.set("player", {**w.me, **b})
        return
    h = w.get("hurt", {})
    if b["wounds"] or b["poison"] or b["blood"] > 1 or b["fever"] > 1:
        h[who] = b
    else:
        h.pop(who, None)
    w.set("hurt", h)


def penalty(w, who):
    b, now = load(w, who), w.minute
    p = max([0] + [x["depth"] - 1 for x in b["wounds"] if x["healed"] < HEAL[x["depth"]] / 2])
    p += (3 if b["blood"] > 45 else 1 if b["blood"] > 20 else 0) + (3 if b["fever"] > 50 else 1 if b["fever"] > 20 else 0)
    return p + sum(2 * x["s"] for x in b["poison"] if x["from"] <= now < x["until"])


def words(w, who="player"):
    b, now, out = load(w, who), w.minute, []
    for x in sorted(b["wounds"], key=lambda x: -x["depth"]):
        name = (BRUISE if x["how"] == "blunt" else DEPTH)[x["depth"]]
        out.append(f"{name} to the {x['where']}" + (", bleeding" if bleeding(x, now) else ", dressed" if x["dressed"] else "") + (", hot and swollen" if x["bad"] else ""))
    out += [t for ok, t in ((b["blood"] > 45, "grey and faint from loss of blood"), (20 < b["blood"] <= 45, "light-headed from loss of blood"), (b["fever"] > 50, "burning with fever"), (20 < b["fever"] <= 50, "feverish"),
                            (any(x["from"] <= now < x["until"] for x in b["poison"]), "sick and heavy-limbed")) if ok]
    return out


def bleeding(x, now):
    return x["how"] == "edge" and not x["dressed"] and BLEED[x["depth"]] > 0 and (x["depth"] > 2 or now - x["at"] < 60)


def add_wound(w, who, depth, how, where=None):
    r = rules.rng(w, "where", who, w.get("rolls", 0))
    b = load(w, who)
    x = dict(where=where or r.choice(WHERE), depth=min(5, depth), how=how, at=w.minute, dressed=False, care=0, bad=False, healed=0)
    b["wounds"].append(x)
    store(w, who, b)
    return x


def add_poison(w, who, s, size=3):
    """s: 1 weakens, 2 can bring somebody down, 3 can kill. A bigger body feels it later."""
    b = load(w, who)
    start = w.minute + 5 * size
    b["poison"].append(dict(s=s, **{"from": start, "until": start + 120 * s, "asked": False}))
    store(w, who, b)


# ------------------------------------------------------------ time passing over a hurt body
def tick(w, minutes, seen, player=True):
    if player and any(w.me.get(k) for k in ("wounds", "blood", "poison", "fever")):
        _tick(w, "player", minutes, seen)
    for nid in list(w.get("hurt", {})):
        _tick(w, nid, minutes, seen)


def _tick(w, who, minutes, seen):
    b, now, me = load(w, who), w.minute, who == "player"
    lost = sum(BLEED[x["depth"]] for x in b["wounds"] if bleeding(x, now)) * minutes / 10
    b["blood"] += lost or -minutes * 6 / 1440
    fell = None
    for p in b["poison"]:
        if p["from"] <= now and not p["asked"]:
            p["asked"] = True
            if me and not w.get("asleep"):
                seen.add("Your arms and legs have gone heavy, and your stomach turns.")
            if p["s"] >= 2 and _fails(w, who, "poison", 7 + 3 * p["s"]):
                fell = "dead" if p["s"] >= 3 else "faint"
    b["poison"] = [p for p in b["poison"] if p["until"] > now]
    if rules.day(now) != rules.day(now - minutes):
        for x in b["wounds"]:
            days = rules.day(now) - rules.day(x["at"])
            if x["bad"]:
                b["fever"] += 6 * x["depth"] - 5 * x["care"]
                x["bad"] = _fails(w, who, f"mend{x['at']}", 13 - 2 * x["care"])
            else:
                x["healed"] += 1
                if days in (2, 3, 4) and x["depth"] >= 2 and x["how"] == "edge" and _fails(w, who, f"clean{x['at']}", 7 + x["depth"] - 2 * x["care"]):
                    x["bad"] = True
                    if me:
                        seen.add(f"The wound in your {x['where']} is hot and tight this morning, and it smells wrong.")
        if not any(x["bad"] for x in b["wounds"]):
            b["fever"] = max(0, b["fever"] - 20)
        if me:  # the deep ones leave a mark
            marks = [x["where"] for x in b["wounds"] if x["healed"] >= HEAL[x["depth"]] and x["depth"] >= 3 and x["where"] not in w.get("scars", [])]
            if marks:
                w.set("scars", w.get("scars", []) + marks)
        b["wounds"] = [x for x in b["wounds"] if x["healed"] < HEAL[x["depth"]]]
    if not me and lost and now - max(x["at"] for x in b["wounds"]) >= 15 and b["blood"] < FAINT:  # people see to themselves, or to each other
        for x in b["wounds"]:
            x["dressed"], x["care"] = True, max(x["care"], 3 if w.npc(who)["is_local"] else 1)
    before = load(w, who)["blood"]
    store(w, who, b)
    cause = "of loss of blood" if b["blood"] >= FAINT else "of a fever in a wound" if b["fever"] >= 80 else "of poison" if fell else None
    if b["blood"] >= DEAD or b["fever"] >= 100 or fell == "dead":
        die(w, who, cause, seen)
    elif fell or b["fever"] >= 80 or b["blood"] >= FAINT > before:
        faint(w, who, cause, seen)


def _fails(w, who, what, dc):
    r = rules.rng(w, "body", who, what, w.minute)
    return r.randint(1, 10) + r.randint(1, 10) < dc


def faint(w, who, cause, seen):
    if who == "player":
        return sim.collapse(w, seen, cause)
    w.x("UPDATE npcs SET doing='lying senseless', held_until=? WHERE id=?", w.minute + 360, who)
    if w.npc(who)["place"] == w.here and not w.get("asleep"):
        seen.add(f"{sim.label(w.npc(who))} goes down and does not get up.")


def die(w, who, cause, seen, tell=True):
    if who == "player":
        seen.dead, seen.cut = f"{w.me['name']} died {cause}.", "dead"
        w.set("dead", seen.dead)
        return
    n = w.npc(who)
    if not n or n["doing"] == "dead":
        return
    near = [m["id"] for m in w.present(n["place"]) if m["id"] != who]
    w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes) VALUES(?,'fixture','[]','place',?,'','','',?)", f"body of {sim.label(n)}", n["place"], f"dead {cause}")
    w.x("UPDATE items SET holder_type='place',holder_id=?,slot='',rest_type=NULL,owner='' WHERE holder_type='npc' AND holder_id=?", n["place"], who)
    w.x("UPDATE npcs SET place='', home='', doing='dead', sched='0 gone dead', rest_sched='0 gone dead', variants='[]', held_until=? WHERE id=?", 10 ** 12, who)
    w.set("gone", {**w.get("gone", {}), who: dict(minute=w.minute, place=n["place"], found=bool(near), cause=cause)})
    h = w.get("hurt", {})
    h.pop(who, None)
    w.set("hurt", h)
    if near:
        found(w, who, near)
    if tell and n["place"] == w.here and not w.get("asleep"):
        seen.add(f"{sim.label(n)} is dead.")


def found(w, who, near):
    n, g = w.npc(who), w.get("gone", {})
    g[who]["found"] = True
    w.set("gone", g)
    social.add_fact(w, f"{n['name']} is dead, {g[who]['cause']}.", 0, near)
    for m in near:
        vectors.remember(w, m, f"You saw {n['name']} dead at {w.place(g[who]['place'])['name']}.", "event")


def find_bodies(w):
    for who, g in w.get("gone", {}).items():
        if not g["found"]:
            near = [m["id"] for m in w.present(g["place"])]
            if near:
                found(w, who, near)


# ------------------------------------------------------------ attacking
def skill(w, who, kind="fighting"):
    if who == "player":
        return w.me["skills"].get(kind, 0)
    n = w.npc(who)
    trade = n["trade"].lower() + n["roles"]
    if n["age"] < 16 or n["age"] > 72:
        return 0
    if any(x in trade for x in ("soldier", "guard", "hunter", "trapper", "bailiff", "poacher", "forester")):
        return 5
    return (3 if any(x in trade for x in ("smith", "feller", "sawyer", "drover")) else 2) if kind == "fighting" else 1


def in_hand(w, who):
    hid = "player" if who == "player" else who
    rows = w.all("SELECT * FROM items WHERE holder_type=? AND holder_id=? AND qty>0 AND slot LIKE '%hand%' ORDER BY id", "player" if who == "player" else "npc", hid)
    return max(rows, key=lambda i: gear.FORMS.get(gear.form_of(i["name"]), dict(base=-1))["base"], default=None)


def guard(w, who):
    n = w.npc(who) if who != "player" else None
    if (n and asleep(n)) or (who == "player" and w.get("asleep")):
        return None
    return skill(w, who) // 2 + gear.q(w, in_hand(w, who), "guard", 2) - penalty(w, who)


def depth_of(force):
    return 1 if force <= 1 else 2 if force <= 3 else 3 if force <= 5 else 4 if force <= 7 else 5


def bite(w, it, shot, margin):
    """How hard a blow that lands lands."""
    g = gear.of(w, it)
    f = gear.FORMS.get(g["form"]) if it else None
    if not f:
        return (0 if it else -1) + margin // 4, "blunt", 3
    force = f["base"] + gear.q(w, it, "force") + (gear.q(w, shot, "force") if shot else 0) + margin // 4
    if f["how"] == "edge" and "keeps" in f["names"] and g.get("keen", 70) < 25:
        force -= 1
    return force, f["how"], f["cap"]


def range_dc(w, it, paces, size=0):
    """Further is harder, and further than the thing carries is harder again."""
    carry = q_range(w, it)
    return 11 + 3 * ((max(1, paces) - 1) // 10) + (3 * (1 + int(paces - carry) // 10) if paces > carry else 0) + size


def q_range(w, it):
    base, v = gear.RANGE.get(gear.of(w, it)["form"], 8), gear.q(w, it, "range")
    return base * (1 + (.17 if v < 0 else .13) * v)


def strike(w, who, target, it, kill, c, shot=None, paces=1, at=""):
    """One attack by one person on another. Everything about it is settled here. Returns plain facts."""
    me, facts = w.me, []
    name = "You" if who == "player" else sim.label(w.npc(who))
    them = "you" if target == "player" else sim.label(w.npc(target))
    f = gear.FORMS.get(gear.of(w, it)["form"]) if it else None
    kind = f["skill"] if f else "fighting"
    g = guard(w, target)
    dc = range_dc(w, it, paces) if kind == "shooting" else 11 + (g if g is not None else -6) - (1 if f and f["reach"] > gear.FORMS.get(gear.of(w, in_hand(w, target))["form"], dict(reach=0))["reach"] else 0)
    aim = gear.q(w, it, "hit", 2) + (gear.q(w, shot, "hit", 2) if shot else 0) - (0 if f or not it else 1)
    where = next((AIMED[x] for x in gear.words(at) if x in AIMED), None)
    aim -= 2 if where in ("head", "hand") else 1 if where else 0  # a chosen mark is harder to hit than whatever is nearest
    if who == "player":
        r = c.roll("fight", kind, max(5, dc), f"Your {'shot' if kind == 'shooting' else 'blow'} at {them}", aim, False)
    else:
        r = rules.roll(w, "fight", skill(w, who, kind) + aim - penalty(w, who), max(5, dc))
    natural, using = sum(r["dice"]), f" with the {it['name']}" if it else ""
    if not r["ok"]:
        facts.append(f"{name} {'miss' if who == 'player' else 'misses'} {them}{using}.")
    else:
        force, how, cap = bite(w, it, shot, r["margin"])
        depth = min(cap, depth_of(force + (3 if g is None else 0)), 5 if kill else 3)
        x = add_wound(w, target, depth, how, where)
        facts.append(f"{name} {'hit' if who == 'player' else 'hits'} {them}{using}: {(BRUISE if how == 'blunt' else DEPTH)[depth]} to the {x['where']}.")
        tip = gear.of(w, shot or it).get("tip") if (shot or it) else None
        if tip and how == "edge":
            add_poison(w, target, tip)
            if not shot:
                gear.put(w, it["id"], {**gear.of(w, it), "tip": 0})  # it is wiped off by use
        if depth == 5:
            die(w, target, f"of {'a blow from' if how == 'blunt' else 'a wound given by'} {me['name'] if who == 'player' else w.npc(who)['name']}", c.seen, False)
            if target != "player":
                facts.append(f"{them} is dead.")
        elif target == "player":
            c.seen.cut = c.seen.cut or "hurt"
    if it:
        gear.used(w, it)
        gear.dull(w, it, 8)
        broke = gear.wear(w, it, natural)
        if broke:
            facts.append(broke)
        elif natural <= 3 and gear.q(w, it, "grip") <= 0 and who == "player" and "grip" in (f or dict(names={}))["names"]:
            w.x("UPDATE items SET holder_type='place',holder_id=?,slot='',inside=0 WHERE id=?", w.here, it["id"])
            facts.append(f"The {it['name']} slips out of your hand.")
    _known(w, who, target, r["ok"])
    if c and "player" in (who, target):
        from . import feats
        other, foe = w.npc(target if who == "player" else who), w.get("foe") or {}
        came = foe.get("npc") == other["id"] and not foe.get("began")  # they came at the player, and not the other way about
        foe = dict(foe_skill=skill(w, other["id"]), foe_armed=bool(in_hand(w, other["id"])))
        if came and who == "player" and r["ok"] and kind == "fighting":
            feats.saw(w, c, "defended", r, bare=not it, **foe)
        elif came and target == "player" and not r["ok"]:
            feats.saw(w, c, "evaded", missed_by=-r["margin"], bare=not in_hand(w, "player"), **foe)
    return facts


def _known(w, who, target, landed):
    """People who were there know who struck whom, and those struck do not forget it."""
    a, b = (w.me["name"] if x == "player" else w.npc(x)["name"] for x in (who, target))
    if target != "player":
        social.shift(w, target, who, -3)
        if w.npc(target)["held_until"] < 10 ** 11:
            w.x("UPDATE npcs SET held_until=MAX(held_until,?) WHERE id=?", w.minute + 10, target)
    near = [n["id"] for n in w.present()]
    key = f"{rules.day(w.minute)}:{who}:{target}"
    if near and w.get("struck") != key:
        w.set("struck", key)
        social.add_fact(w, f"{a} {'attacked' if landed else 'went for'} {b} at {w.place(w.here)['name']}.", 1, near, [x for x in (who, target)])


# ------------------------------------------------------------ mending
def tend(w, who, healer, bonus, c=None):
    """Clean, close and bind whatever is worst. Returns a plain fact."""
    b, now = load(w, who), w.minute
    todo = sorted([x for x in b["wounds"] if not x["dressed"] or x["bad"]], key=lambda x: (-bleeding(x, now), -x["depth"]))
    whom = ("your" if who == "player" else sim.label(w.npc(who)) + "'s")
    if not todo:
        return f"There is nothing on {'you' if who == 'player' else sim.label(w.npc(who))} that wants tending."
    x, dc = todo[0], 7 + 2 * todo[0]["depth"]
    if c and healer == "player":
        r = c.roll("tend", "healing", dc, f"Tending {whom} {x['where']}", bonus, True)
    else:
        n = w.npc(healer)
        r = rules.roll(w, "tend", (6 if "herbs" in n["roles"] or any(k in n["trade"].lower() for k in ("heal", "herb", "midwife", "surgeon", "leech")) else 1) + bonus, dc)
    if r["ok"]:
        if c and healer == "player":
            from . import feats
            feats.saw(w, c, "tended", r, depth=x["depth"], gone_bad=bool(x["bad"]), own=who == "player", dressing=max(0, bonus))
        x["dressed"], x["care"] = True, max(x["care"], min(5, 1 + r["margin"] // 3 + max(0, bonus)))
        store(w, who, b)
        return f"The wound in {whom} {x['where']} is cleaned and bound, and the bleeding has stopped."
    return f"{whom[:1].upper() + whom[1:]} {x['where']} is bound, but not well: {'the blood comes through' if bleeding(x, now) else 'it will have to be done again'}."
