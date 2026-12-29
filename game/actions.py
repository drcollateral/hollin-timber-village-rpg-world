"""Turns proposals into facts. If a rule here says no, it did not happen, whatever anybody writes about it."""
import json
import re

import networkx as nx

from . import alter, bodies, carry, craft, crafts, crowd, feats, fires, gear, harm, jobs, life, looks, manifest, names, owners, parts, people, rules, sim, social, vectors, wares, water, wild
from .db import asleep

J = json.loads


class Ctx:
    """Collects what one turn did."""

    missing = False  # true once something was to be taken up and was not: whatever was to be done with it cannot be
    stuck = False  # true once they have set out for somewhere and could not go

    def __init__(self, world):
        self.w, self.facts, self.rolls, self.minutes = world, [], [], 0
        self.seen, self.spoke, self.arrived, self.addressed, self.did = sim.Seen(), False, False, [], False
        self.happened = False  # whether anything the player tried came to anything
        self.had = {i["id"] for i in manifest.carried(world)}  # what the player had when the turn began
        self.unseen, self.became = False, {}  # one taken off a stack is a new thing, and is meant by the same id for the rest of the turn

    def fact(self, s):
        self.facts.append(s)

    def roll(self, stream, skill, dc, what, extra=0, verdict=True, spent=0, taught=0):
        me = self.w.me
        bonus = me["skills"].get(skill, 0) + crafts.helps(self.w, skill) + me.get("fog_mod", 0) - water.blunts(me) - (2 if me["fatigue"] > 85 else 1 if me["fatigue"] > 70 else 0) - (2 if me.get("cold", 0) > 60 else 0) - harm.penalty(self.w, "player") + extra
        r = rules.roll(self.w, stream, bonus, dc)
        self.rolls.append(f"{what}: {skill}, {r['dice'][0]}+{r['dice'][1]}{bonus:+d} = {r['total']} against {dc}" + (f": {'done' if r['ok'] else 'not done'}" if verdict else ""))
        craft.tried(self.w, skill, dc, self, r, spent, taught)
        return r

    def line(self, text, speaker="", kind="act", quiet_to=None):
        record(self.w, text, speaker, kind, visible=0, quiet_to=quiet_to)

    def pass_time(self, minutes, activity="idle", resting=False):
        before = self.seen.minutes
        sim.advance(self.w, minutes, activity, resting, self.seen)
        self.minutes += self.seen.minutes - before


def record(w, text, speaker, kind, visible, quiet_to=None, place=None, minute=None, witnesses=None):
    """Write one line of the world's record, and who perceived it."""
    place, minute = place or w.here, w.minute if minute is None else minute
    lid = w.x("INSERT INTO lines(turn,minute,place,speaker,kind,text,visible) VALUES(?,?,?,?,?,?,?)", w.turn, minute, place, speaker, kind, text, visible).lastrowid
    if kind in ("speech", "voice", "act"):
        vectors.index(w, [text])
    for n in witnesses if witnesses is not None else [n["id"] for n in w.present(place)]:
        if w.grown_only and not looks.grown(w.npc(n)):
            continue
        version = None
        if quiet_to and n not in quiet_to:
            version = f"({speaker} says something under their breath to {' and '.join(w.npc(q)['name'] if w.npc(q) else w.me['name'] for q in quiet_to)}. You can't make it out.)"
        w.x("INSERT OR IGNORE INTO witness VALUES(?,?,?)", lid, n, version)
        if kind in ("speech", "voice") and not version and place == w.here and names.said(w, text):  # said aloud with the player there, by whoever it was
            w.x("UPDATE npcs SET knows_player=1 WHERE id=?", n)
    return lid


# ------------------------------------------------------------ looking things up
def person(w, ref):
    ref = (ref or "").strip()
    if ref.startswith("n") and ref[1:].isdigit():
        n = w.one("SELECT * FROM npcs WHERE rowid=?", int(ref[1:]))
    else:
        n = w.one("SELECT * FROM npcs WHERE place=? AND (id=? OR lower(name)=? OR lower(name) LIKE ?)", w.here, ref.lower(), ref.lower(), ref.lower() + " %") if ref else None
        if ref and not n:  # "the baker", said before the player had walked in
            its = [x for x in w.all("SELECT * FROM npcs WHERE place=?", w.here) if x["trade"] and x["trade"].lower() == ref.lower().removeprefix("the ")]
            n = its[0] if len(its) == 1 else None
    return n if n and n["place"] == w.here else crowd.person(w, ref)


def item(w, ref):
    if not (ref or "").startswith("i") or not ref[1:].isdigit():
        return None
    return w.one("SELECT * FROM items WHERE id=? AND qty>0 AND ((holder_type='player') OR (holder_type='place' AND holder_id=? AND hidden=0))", int(ref[1:]), w.here)


def move_item(w, it, holder_type, holder_id, slot, n=None, inside=0):
    """Move some or all of a stack, with whatever is in it. Returns the id of the moved item."""
    craft.quality(w, it)  # settled before it changes hands, so that it stays the same afterwards
    if holder_type == "player" and not it["owner"]:  # nobody's until now
        it = {**it, "owner": "player"}
    if inside:  # to put a thing in is to see what is there
        carry.open_up(w, inside)
    n = min(n or it["qty"], it["qty"])
    if n < it["qty"]:
        w.x("UPDATE items SET qty=qty-? WHERE id=?", n, it["id"])
        new = w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,qty,cond,notes,hidden,inside) VALUES(?,?,?,?,?,?,?,?,?,?,?,0,?)",
                  it["name"], it["kind"], it["tags"], holder_type, holder_id, slot, it["owner"], it["material"], n, it["cond"], it["notes"], inside).lastrowid
        w.x("UPDATE items SET (litres,salt,foul,holds)=(SELECT litres,salt,foul,holds FROM items WHERE id=?) WHERE id=?", it["id"], new)
        gear.copy(w, it["id"], new)
        return new
    w.x("UPDATE items SET holder_type=?,holder_id=?,slot=?,hidden=0,owner=?,inside=? WHERE id=?", holder_type, holder_id, slot, it["owner"], inside, it["id"])
    carry.settle(w)
    return it["id"]


def free_hand(w, it=None):
    """An empty hand. A thing that takes both needs both."""
    held = manifest.carried(w)
    used = {i["slot"] for i in held if not it or i["id"] != it["id"]}
    if any("hand" in i["slot"] and carry.size(i) == carry.HUGE for i in held if not it or i["id"] != it["id"]) or (it and carry.size(it) == carry.HUGE and used & {"right hand", "left hand"}):
        return None
    return next((h for h in ("right hand", "left hand") if h not in used), None)


def into_hands(w, it, n=None):
    """Hands first, then a bag or a pocket. None means no room, or too much to lift."""
    if carry.too_much(w, it, n):
        return None
    slot, box = free_hand(w, it), 0
    if not slot:
        box = carry.room_for(w, it, n)
        if box is None:
            return None
        slot = "pack"
    return move_item(w, it, "player", "player", slot, n, box)


def make_item(w, name, kind, tags, holder_type, holder_id, slot, material="", owner="player", notes="", cond=100):
    return w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes,cond) VALUES(?,?,?,?,?,?,?,?,?,?)",
               name, kind, json.dumps(tags), holder_type, holder_id, slot, owner, material, notes, cond).lastrowid


def owner_name(w, it):
    n = w.npc(it["owner"]) if it["owner"] and it["owner"] != "player" else None
    return sim.label(n) if n else None


# ------------------------------------------------------------ the acts
SEEING = ("look", "search", "gesture", "wait")  # these are done even when they change nothing


HANDLING = {"eat", "give", "show", "hold", "stow", "wear", "put_down", "sell", "look", "butcher", "cook", "tend", "coat", "alter", "fit", "take_apart", "attack", "kindle", "drink", "fill", "pour", "catch_rain"}


def _brought(w, ref, c):
    """Something an earlier step of the same turn brought to hand. It had no id when the plan was made, so it is asked for by name."""
    if ref in c.became:
        return c.became[ref]
    said = _plain(w, ref)
    if not said or item(w, ref) or person(w, ref):
        return ref
    got = [i for i in manifest.carried(w) if i["id"] not in c.had and _words(said) and _words(said) <= _words(i["name"])]
    return f"i{got[-1]['id']}" if got else ref


def _lying(w, ref, own):
    """Something lying here by its plain name, for when it was asked for from another place. own: the player's; if not, what is nobody's."""
    said = _words(_plain(w, ref)) if ref and not item(w, ref) else set()
    fits = [i for i in manifest.items_at(w, w.here) if said and said <= _words(i["name"]) and i["kind"] != "fixture" and (i["owner"] == "player" if own else not i["owner"])]
    return min(fits, key=lambda i: len(_words(i["name"])), default=None)


def perform(w, act, c):
    fn = globals()["do_" + act.verb]
    if act.verb in HANDLING:
        act = act.model_copy(update=dict(target=_brought(w, act.target, c), weapon=_brought(w, act.weapon, c), parts=[_brought(w, x, c) for x in act.parts]))
    elif act.verb != "take":
        act = act.model_copy(update={k: c.became.get(getattr(act, k), getattr(act, k)) for k in ("target", "weapon")})
    c.unseen = False
    mark = lambda: (w.con.total_changes, c.minutes, len(c.rolls), len(c.addressed), c.spoke)
    was = mark()
    fn(w, act, c)
    if act.verb not in ("hunt", "attack", "catch", "go"):  # those see to it themselves
        shouted = act.verb == "say" and act.speech.strip().endswith("!") and not act.quiet
        wild.noise(w, c, f"{act.outward} {act.detail}" + " shout" * shouted, act.verb == "say" and not act.quiet)
    wild.loose(w, c)
    if act.verb not in SEEING and act.advance not in ("bare", "ask") and mark() == was:
        return  # it was refused: nothing in the world is different, so there was nothing for anybody to see
    c.did = c.happened = True
    if act.verb not in ("say", "go") and not c.unseen and act.outward.strip() and not c.seen.cut:
        c.line(act.outward.strip())


def do_say(w, a, c):
    who = person(w, a.to) if a.to else None
    text = a.speech.strip()
    if not text:
        return
    me = w.me["name"]
    c.spoke = True
    if who:
        c.addressed.append(who["id"])
        if asleep(who):
            c.fact(f"{sim.label(who)} was asleep and wakes." if sim.wake(w, who) else f"{sim.label(who)} does not stir.")
    quiet = [who["id"]] if a.quiet and who else None
    c.line(f"\"{text}\"" + (f" (to {who['name']})" if who else ""), me, "speech", quiet)
    c.pass_time(max(1, len(text) // 400 + 1))


def do_wash(w, a, c):
    p = w.place(w.here)
    if not p["indoor"] and not re.search(r"\bwell\b", p["name"].lower()) and not re.search(r"\b(beck|pump|pond|river|stream|ford|trough|lake|pool)\b", f"{p['name']} {p['description']}".lower()):
        c.fact("There is no water here to wash in.")
        return
    c.pass_time(max(15, min(a.minutes or 20, 60)))
    me = w.me
    me["grime"], me["dust"] = 0, 0
    if not p["indoor"]:
        me["cold"] = min(100, me.get("cold", 0) + 10)
    w.set("player", me)
    c.fact("You wash, face and hands and the rest, and shake the dust out of your clothes." + ("" if p["indoor"] else " The water is cold."))


def do_gesture(w, a, c):
    c.fact(a.outward)
    who = person(w, a.to)
    if who:
        c.addressed.append(who["id"])
    c.pass_time(1)


def route(w, dest):
    g = nx.Graph()
    known = {p["id"] for p in w.all("SELECT id FROM places WHERE known=1")}
    for l in w.all("SELECT * FROM links WHERE known=1 OR hidden_dc=0"):
        if l["known"] or (l["a"] == w.here or l["b"] == w.here) or (l["a"] in known and l["b"] in known):
            g.add_edge(l["a"], l["b"], weight=l["minutes"], id=l["id"])
    try:
        return nx.shortest_path(g, w.here, dest, "weight"), g
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None, g


def _where(w, ref):
    """The place meant, by its id, by a way out of here, or by its plain name. Only what the player knows of."""
    bare = lambda s: re.sub(r"^(the|a|an) ", "", (s or "").strip().lower())
    ways, known = manifest.exits(w), w.all("SELECT id,name FROM places WHERE known=1")
    for e in ways:
        if ref in (e["id"], e["to"]):
            return e["to"]
    return next((p["id"] for p in known if p["id"] == ref), None) or next((p["id"] for p in known if ref and bare(p["name"]) == bare(ref)), None) or next((e["to"] for e in ways if ref and bare(e["name"]) == bare(ref)), None)


def _minutes(n):
    return "1 minute" if n == 1 else f"{n} minutes"


def do_go(w, a, c):
    who = person(w, a.target) or (person(w, a.to) if not a.target else None)
    if who:  # a few steps across the room are not a journey
        c.fact(f"You go over to {sim.label(who)}.")
        c.addressed.append(who["id"])
        c.line(f"{w.me['name']} comes over to {who['name']}.")
        c.pass_time(1)
        return
    dest = _where(w, a.target)
    if dest == w.here:
        c.fact("You are already there.")
        return
    path, g = route(w, dest) if dest else (None, None)
    if not path:
        c.stuck = True
        c.fact("You know of no way there from here.")
        return
    if not _get_away(w, c):
        return
    me, start, before, first = w.me, w.here, c.minutes, not w.place(dest)["visited"]
    for here, there in zip(path, path[1:]):
        minutes = g[here][there]["weight"]
        a_, b_ = w.place(here), w.place(there)
        outdoors = not (a_["indoor"] and b_["indoor"])
        slow = 1.0 + (carry.SLOWER[carry.burden(w)] + water.slow(w.me) if minutes > 1 else 0)
        if minutes > 5 and outdoors:
            slow += {"daylight": 0, "half light": .1, "dark": .45}[rules.light(w, w.minute)]
            we = w.get("weather")
            slow += .1 * max(0, we["rain"] - 1) + (.15 if me["fatigue"] > 75 else 0)
        total = max(1, round(minutes * slow))
        if here == start:
            c.line(f"{w.me['name']} leaves.")
        c.pass_time(total // 2 if total > 1 else 0, "travel")
        if c.seen.cut in ("dead", "rescued"):
            return
        if c.seen.cut and total > 20:
            c.fact(f"You stop on the way from {a_['name']} toward {b_['name'] if b_['known'] else 'wherever this goes'}, still nearer to where you set out.")
            return
        w.set("place", there)
        w.x("UPDATE links SET known=1 WHERE id=?", g[here][there]["id"])
        new = not b_["known"]
        w.x("UPDATE places SET known=1, visited=visited+1 WHERE id=?", there)
        w.x("UPDATE lore SET discovered_by_player=1 WHERE place_id=?", there)
        c.pass_time(total - total // 2, "travel")
        if c.seen.cut in ("dead", "rescued"):
            return
        if new:
            c.fact(f"You have not been here before. This is {b_['name']}.")
        if c.seen.cut and there != dest:
            c.fact(f"You have stopped at {b_['name']}.")
            break
    here = w.place(w.here)
    water.slop(w, c.minutes - before)
    wild.outskirts(w)
    life.arrive(w)
    c.arrived = True
    feats.saw(w, c, "walked", minutes=c.minutes - before, new=first)
    c.fact(f"You came from {w.place(start)['name']} to {here['name']}, {_minutes(c.minutes - before)}.")
    c.line(f"{w.me['name']} comes in." if here["indoor"] else f"{w.me['name']} comes along.")
    for n in w.present():
        if not n["is_local"] and not n["known_name"]:
            c.fact(f"Someone here you do not know: {n['epithet']}.")


def _get_away(w, c):
    """Turning your back on somebody who is coming at you is a risk."""
    k = wild.quarry(w)
    if k and k.get("charging"):
        wild.charge(w, k, c)
        w.set("quarry", None)
        return c.seen.cut not in ("dead", "rescued")
    f = w.get("foe") or {}
    n = w.npc(f.get("npc", ""))
    if not n or n["place"] != w.here or asleep(n) or w.turn - f["turn"] > 1:
        return True
    r = c.roll("flee", "footing", 11 + harm.skill(w, n["id"]) // 2, f"Getting away from {sim.label(n)}")
    if r["ok"] and not f.get("began"):
        feats.saw(w, c, "got_away", r, foe_skill=harm.skill(w, n["id"]), foe_armed=bool(harm.in_hand(w, n["id"])))
    if not r["ok"]:
        for s in harm.strike(w, n["id"], "player", harm.in_hand(w, n["id"]), f.get("kill", False), c):
            c.fact(s)
    w.set("foe", None)
    return c.seen.cut not in ("dead", "rescued")


def _details(w, c, extra):
    p = w.place(w.here)
    seen = w.get("details_seen", [])
    found = 0
    for k, d in enumerate(p["details"]):
        key = f"{p['id']}:{k}"
        if key in seen:
            continue
        r = rules.rng(w, "look", key, rules.day(w.minute), extra)
        total = r.randint(1, 10) + r.randint(1, 10) + w.me["skills"].get(d["skill"], 0) + extra + w.me.get("fog_mod", 0)
        if rules.light(w, w.minute) == "dark" and not p["indoor"]:
            total -= 4
        if total >= d["dc"]:
            seen.append(key)
            found += 1
            c.fact("On looking closely: " + d["text"])
            if total - max(0, extra - 3) >= d["dc"]:  # not when it was an easy try at something else that turned it up
                feats.saw(w, c, "noticed", dc=d["dc"], skill=d["skill"])
            break  # one thing at a time
    w.set("details_seen", seen)
    return found


def do_look(w, a, c):
    it = item(w, a.target)
    if it:
        craft.look_over(w, it, c)
        c.fact(f"Looking at the {it['name']}: {it['material'] or 'nothing special'}; {('condition ' + ('sound' if it['cond'] > 70 else 'worn' if it['cond'] > 35 else 'poor'))}. {it['notes']}. {gear.tell(w, it)}".replace("..", ".").strip())
        if carry.space(it) and (it["holder_type"] == "player" or it["owner"] in ("", "player")):
            carry.open_up(w, it["id"])
            c.fact(f"In it: {', '.join(manifest.qty(x) for x in carry.within(w, it['id'])) or 'nothing'}. It is {carry.fullness(w, it)}.")
        g = craft.grade(w, it)
        if g:
            detail = "; ".join(f"{p} {craft.TIERS[q]}" for p, q in craft.parts_of(w, it).items())
            c.rolls.append(f"{it['name'].capitalize()}: {g}" + (f" ({detail})" if detail else ""))
            c.fact(f"Its make and state, exactly: {g}." + (f" Part by part: {detail}." if detail else ""))
        c.pass_time(2)
        return
    who = person(w, a.target)
    if who:
        hurt = harm.words(w, who["id"])
        c.fact(f"{sim.label(who)}: {who['look']} At the moment: {who['doing']}." + (f" Hurt: {', '.join(hurt)}." if hurt else ""))
        c.pass_time(1)
        return
    c.fact("You look the place over.")
    _details(w, c, 0)
    c.pass_time(max(3, min(a.minutes, 30)))


def do_search(w, a, c):
    c.pass_time(max(20, min(a.minutes, 180)))
    if c.seen.cut:
        return
    found = _details(w, c, 3)
    for l in w.all("SELECT * FROM links WHERE known=0 AND hidden_dc>0 AND (a=? OR b=?)", w.here, w.here):
        r = rules.rng(w, "trail", l["id"], rules.day(w.minute))
        if r.randint(1, 10) + r.randint(1, 10) + w.me["skills"]["fieldcraft"] + 3 >= l["hidden_dc"]:
            w.x("UPDATE links SET known=1 WHERE id=?", l["id"])
            c.fact(f"You find a way you had not known: {l['label_ab'] if l['a'] == w.here else l['label_ba']}.")
            feats.saw(w, c, "way_found", dc=l["hidden_dc"])
            found += 1
    if w.place(w.here)["indoor"]:
        for i in w.all("SELECT * FROM items WHERE holder_type='place' AND holder_id=? AND hidden=1", w.here)[:6]:
            r = rules.rng(w, "rummage", i["id"], rules.day(w.minute))
            if r.randint(1, 10) + r.randint(1, 10) + w.me["skills"]["notice"] >= 13:
                w.x("UPDATE items SET hidden=0 WHERE id=?", i["id"])
                c.fact(f"You turn up: {i['name']}{', ' + i['notes'] if i['notes'] else ''}.")
                found += 1
                break
    if not found:
        c.fact("You find nothing you did not expect to.")


def do_take(w, a, c):
    it = item(w, a.target)
    who = person(w, a.to) if a.to and not it else None
    if not it and not who:
        it = _lying(w, a.target, True)
    if who and owners.from_person(w, a, who, c):
        return
    ware = _on_sale(w, a.target.removeprefix("p:")) if not it else None
    if ware:
        if a.copper > 0 and any(n["id"] in (ware["seller"], DEPUTY.get(ware["seller"])) for n in w.present()):
            do_buy(w, a, c)  # there is somebody to take the money
        else:
            wares.help_oneself(w, ware, a, c)
        return
    if bodies.set_of(w, it) and a.detail:  # one bone out of a set, wherever the set is
        bodies.take_out(w, it, a.detail, a.quantity, c)
        return
    it = it or _lying(w, a.target, False)
    if not it and (said := _words(_plain(w, a.target))):
        it = next((i for i in manifest.carried(w) if said <= _words(i["name"])), None)
    if it and it["holder_type"] == "player":
        c.fact(f"You have the {it['name']} already.")
        return
    c.missing = True
    if not it:
        c.fact("There is no such thing here to take.")
        return
    if it["kind"] == "fixture" or it["name"] == "larch baulk":
        c.fact(f"The {it['name']} is not something one person can carry off.")
        return
    got = into_hands(w, it, a.quantity if a.quantity >= 1 else 1)
    if not got:
        c.fact(f"You cannot lift the {it['name']} on top of all you are carrying." if carry.too_much(w, it, a.quantity if a.quantity >= 1 else 1) else
               f"The {it['name']} takes both hands, and yours are not free." if carry.size(it) == carry.HUGE else f"Your hands are full and there is nowhere to put it; the {it['name']} stays where it is.")
        return
    c.missing = False
    c.became[a.target] = f"i{got}"
    o = owner_name(w, it)
    c.fact(f"You have the {it['name']}." + (f" It belongs to {o}." if o else ""))
    owners.took(w, it, got, a.quiet, c)
    c.pass_time(1)


def do_put_down(w, a, c):
    it = item(w, a.target)
    if not it or it["holder_type"] != "player":
        c.fact("You are not carrying that.")
        return
    way = next((e for e in manifest.exits(w) if a.to and a.to in (e["id"], e["to"])), None)
    if way:  # thrown through to the next room
        if way["minutes"] > 1:
            c.fact(f"That is too far to throw the {it['name']}.")
        elif carry.size(it) >= carry.LARGE:
            c.fact(f"The {it['name']} is too big to throw there.")
        else:
            thrown = move_item(w, it, "place", way["to"], "", a.quantity if a.quantity >= 1 else None)
            spilt = it.get("litres") and water.open_topped(it)
            if spilt:
                w.x("UPDATE items SET litres=0,salt=0,foul=0 WHERE id=?", thrown)
            c.fact(f"You throw the {it['name']}, and it lands out of reach: {way['name']}.{' The water goes everywhere.' if spilt else ''}")
            c.pass_time(1)
        return
    move_item(w, it, "place", w.here, "", a.quantity if a.quantity >= 1 else None)
    c.fact(f"You have put down the {it['name']}{', with what is in it' if carry.within(w, it['id']) else ''}.")
    c.pass_time(1)


def _reach(w, a, c):
    """A thing to be moved about on the person, or None and the reason said."""
    it = item(w, a.target)
    if not it:
        c.fact("There is no such thing within reach.")
    elif it["kind"] == "fixture":
        c.fact(f"The {it['name']} does not move.")
    elif carry.too_much(w, it, 1):
        c.fact(f"You cannot lift the {it['name']} on top of all you are carrying.")
    else:
        return it
    return None


def do_hold(w, a, c):
    it = _reach(w, a, c)
    if not it or ("hand" in it["slot"] and it["holder_type"] == "player"):
        return
    slot = free_hand(w, it)
    if not slot:
        c.fact(f"The {it['name']} takes both hands, and yours are not free." if carry.size(it) == carry.HUGE else "Both your hands are full.")
        return
    c.became[a.target] = f"i{move_item(w, it, 'player', 'player', slot, 1)}"
    c.fact(f"You are holding the {it['name']}.")


def do_stow(w, a, c):
    """Put something away: into the container named, or wherever it best goes."""
    it = _reach(w, a, c)
    if not it:
        return
    n = min(it["qty"], a.quantity if a.quantity >= 1 else 1)
    box = item(w, a.to)
    if box:
        if not carry.space(box):
            c.fact(f"The {box['name']} is not something to put things in.")
        elif it["inside"] == box["id"]:
            c.fact(f"The {it['name']} is in the {box['name']} already.")
        elif not carry.fits(w, it, box, n):
            c.fact(f"The {it['name']} will not go into the {box['name']}" + (": there is not the room left." if carry.size(it) < carry.LARGE and box["id"] != it["id"] else "."))
        else:
            carry.open_up(w, box["id"])
            c.became[a.target] = "i%d" % move_item(w, it, box["holder_type"], box["holder_id"], "pack" if box["holder_type"] == "player" else "", n, box["id"])
            c.fact(f"You put the {it['name']} into the {box['name']}.")
            c.pass_time(1)
        return
    held = [i for i in manifest.carried(w) if i["id"] != it["id"]]
    count = lambda slot: sum(i["slot"] == slot for i in held)
    if carry.slung(it) and sum(carry.slung(i) and i["slot"] == "worn" for i in held) < carry.SLINGS:
        slot, where, inside = "worn", "over your shoulder", 0
    elif it["kind"] in ("tool", "made") and carry.size(it) < carry.LARGE and carry.noun(it) not in carry.LONG and set(J(it["tags"])) & {"cut", "carve", "split", "bore", "fire"} and count("belt") < carry.BELT:
        slot, where, inside = "belt", "at your belt", 0
    elif carry.noun(it) in carry.LONG and not count("back"):
        slot, where, inside = "back", "on your back", 0
    else:
        inside = carry.room_for(w, it, n)
        if inside is None:
            if it["kind"] == "tool" and carry.size(it) < carry.LARGE and count("belt") < carry.BELT:
                slot, where, inside = "belt", "at your belt", 0
            else:
                c.fact(f"You have nothing the {it['name']} will go in.")
                return
        else:
            slot, where = "pack", f"in the {w.one('SELECT name FROM items WHERE id=?', inside)['name']}" if inside else "in a pocket"
    c.became[a.target] = f"i{move_item(w, it, 'player', 'player', slot, n, inside)}"
    c.fact(f"You put the {it['name']} away {where}.")


def do_wear(w, a, c):
    it = _reach(w, a, c)
    if not it:
        return
    if it["kind"] != "clothing" and not carry.slung(it):
        c.fact(f"The {it['name']} is not something to wear.")
        return
    if carry.slung(it) and sum(carry.slung(i) and i["slot"] == "worn" for i in manifest.carried(w) if i["id"] != it["id"]) >= carry.SLINGS:
        c.fact("You have as many bags slung on you as will hang there.")
        return
    move_item(w, it, "player", "player", "worn", 1)
    c.fact(f"You have the {it['name']} {'over your shoulder' if carry.slung(it) else 'on'}.")


def do_give(w, a, c):
    it, who = item(w, a.target), person(w, a.to)
    if not it or it["holder_type"] != "player" or not who or asleep(who):
        c.fact("That cannot be handed over.")
        return
    iid = move_item(w, it, "npc", who["id"], "right hand", a.quantity if a.quantity >= 1 else 1)
    w.x("UPDATE items SET owner=? WHERE id=?", who["id"], iid)
    if carry.within(w, iid):
        w.x("UPDATE items SET owner=? WHERE inside=? AND owner='player'", who["id"], iid)
        c.fact("What was in it goes with it.")
    c.addressed.append(who["id"])
    c.fact(f"{sim.label(who)} now has the {it['name']}.")
    c.line(f"{w.me['name']} hands {who['name']} the {it['name']}.")
    c.pass_time(1)


def do_show(w, a, c):
    it, who = item(w, a.target), person(w, a.to)
    if not it:
        c.fact("There is no such thing within reach.")
        return
    if who:
        c.addressed.append(who["id"])
        w.set("shown", dict(item=it["id"], npc=who["id"], turn=w.turn))
    c.fact(f"You show the {it['name']}{' to ' + sim.label(who) if who else ''}.")
    c.line(f"{w.me['name']} shows {who['name'] if who else 'the room'} the {it['name']}{' (' + it['notes'] + ')' if it['notes'] else ''}.")
    c.pass_time(1)


def do_pay(w, a, c):
    who, me = person(w, a.to), w.me
    if not who and wares.leave_coin(w, a.copper, c):
        return
    if not who or a.copper <= 0:
        c.fact("There is nobody here to pay.")
        return
    if me["coin"] < a.copper:
        c.fact(f"You have only {rules.money(me['coin'])}.")
        return
    me["coin"] -= a.copper
    w.set("player", me)
    w.x("UPDATE npcs SET coin=coin+? WHERE id=?", a.copper, who["id"])
    c.addressed.append(who["id"])
    c.fact(f"You pay {sim.label(who)} {rules.money(a.copper)}. You have {rules.money(me['coin'])} left.")
    c.line(f"{w.me['name']} pays {who['name']} {rules.money(a.copper)}.")
    c.pass_time(1)


def _deliver(w, name, kind, tags, material, c, qty=1, by=""):
    """Put bought goods in hand, in the bag, or at your feet."""
    iid = make_item(w, name, kind, tags, "place", w.here, "", material)
    w.x("UPDATE items SET qty=?,notes=? WHERE id=?", qty, f"from the forge, by {by}" if by else "", iid)
    got = into_hands(w, w.one("SELECT * FROM items WHERE id=?", iid))
    if not got:
        c.fact(f"You have no way to carry the {name} as you are, so it is set down beside you.")
    return got or iid


ANY = {"food": re.compile(r"\b(bite|food|meal|breakfast|dinner|supper|to eat)\b"), "drink": re.compile(r"\bto drink\b|^(a )?drink$")}
SMALL = {"a", "an", "of", "the", "and", "pound", "quart", "sack", "score", "pint", "cup", "bowl", "pot", "pair", "half", "some"}


def _words(s):
    return {x.rstrip("s") for x in re.findall(r"[a-z]+", s.lower())} - SMALL


def _any_kind(what):
    """'food' or 'drink' when somebody only says they want something to eat or to drink."""
    return next((k for k, r in ANY.items() if r.search(what.lower().strip())), None)


def _on_sale(w, what, rows=None):
    """Something sold here, by id, by plain name, or as any food or drink: the referee cannot see a shop's ids until the player is standing in it."""
    rows = wares.at(w, w.here) if rows is None else rows
    want = _words(what)
    exact = [r for r in rows if r["id"] == what]
    close = [r for r in rows if want and want <= _words(r["name"])]
    if exact or len(close) == 1:
        return (exact or close)[0]
    kind = None if close else _any_kind(what)
    ready = sorted((r for r in rows if r["kind"] == kind and r["stock"] > 0 and not {"raw", "grain"} & set(J(r["tags"]))), key=lambda r: (r["copper"], r["id"]))
    return ready[0] if kind and ready else None


def _wares(w):
    names = [r["name"] for r in sorted(wares.at(w, w.here), key=lambda r: (r["copper"], r["id"])) if r["stock"] > 0]
    return f" For sale here: {', '.join(names[:8])}." if names else " Nothing is for sale here."


def _plain(w, ref):
    """What a wrong ref was meant for, in words a person would use; empty if it is only an id."""
    it = item(w, ref)
    return it["name"] if it else "" if re.fullmatch(r"[a-z]?\d+|\w:\S*", ref or "") else (ref or "").strip()


DEPUTY = {"berta": "joss", "edda": "rafe", "hetty": "colm", "isa": "pip", "hew": "nan", "nan": "hew"}  # who sells for whom


def do_buy(w, a, c):
    me, n = w.me, max(1, int(a.quantity))
    if a.target.startswith("o") and a.target[1:].isdigit():
        o = w.one("SELECT * FROM offers WHERE id=? AND open=1", int(a.target[1:]))
        seller = w.npc(o["npc_id"]) if o else None
        if not o or seller["place"] != w.here:
            c.fact("That offer is not open.")
            return
        if looks.wronged(w, seller["id"]):
            c.addressed.append(seller["id"])
            c.fact(f"{sim.label(seller)} will not sell to you.")
            return
        if me["coin"] < o["copper"]:
            c.fact(f"It would cost {rules.money(o['copper'])}. You have {rules.money(me['coin'])}.")
            return
        if not _hand_over(w, seller, o["ref"], c):
            c.fact("It is no longer to be had.")
            return
        cost = o["copper"]
        label = o["label"]
        w.x("UPDATE offers SET open=0 WHERE id=?", o["id"])
    else:
        said = _plain(w, a.target)
        tries = (a.target.removeprefix("p:"), said, a.detail, a.outward if _any_kind(a.outward) else "")
        p = next((x for t in tries if t and (x := _on_sale(w, t))), None)
        seller = w.npc(p["seller"]) if p else None
        town = next((x for t in tries if t and (x := _on_sale(w, t, wares.elsewhere(w, w.here)))), None) if not p else None
        if town:
            seller = w.npc(town["seller"])
            c.fact(f"{town['name'].capitalize()} is not sold in here. {sim.label(seller)} sells it in {w.place(town['place'])['name']}.{wares.usually(w, seller)}")
            return
        if not p:
            c.fact(f"You buy nothing: {said or 'what you wanted'} is not sold here, or it is not clear which is meant." + _wares(w))
            return
        if seller["place"] != w.here or asleep(seller):
            deputy = DEPUTY.get(p["seller"])
            d = w.npc(deputy) if deputy else None
            if not d or d["place"] != w.here or asleep(d):
                c.fact(f"{sim.label(seller)} is asleep." if seller["place"] == w.here else f"{sim.label(seller)} is not here to sell it to you.{wares.usually(w, seller)}")
                return
        if looks.wronged(w, seller["id"]):
            c.fact(f"{sim.label(seller)} will not have you sold to.")
            return
        if p["stock"] < n:
            c.fact(f"There {'is only ' + str(p['stock']) if p['stock'] else 'are none'} left.")
            return
        cost = p["copper"] * n
        if me["coin"] < cost:
            c.fact(f"It comes to {rules.money(cost)}. You have {rules.money(me['coin'])}.")
            return
        no = water.refuses(w, p, n, seller) if water.is_sold(p) else ""
        if no:
            c.addressed.append(seller["id"])
            c.fact(no)
            return
        w.x("UPDATE prices SET stock=stock-?, known=1 WHERE id=?", n, p["id"])
        label = p["name"] + (f" (x{n})" if n > 1 else "")
        if water.is_sold(p):
            c.became[a.target] = f"i{water.sold(w, p, n, seller, c)}"
        elif p["kind"] != "service":
            c.became[a.target] = f"i{_deliver(w, p['name'], p['kind'], J(p['tags']), p['material'], c, n, seller['name'] if p['kind'] == 'part' else '')}"
    me = w.me
    me["coin"] -= cost
    w.set("player", me)
    w.x("UPDATE npcs SET coin=coin+? WHERE id=?", cost, seller["id"])
    c.addressed.append(seller["id"])
    c.fact(f"You buy {label} for {rules.money(cost)}. You have {rules.money(me['coin'])} left.")
    c.line(f"{w.me['name']} buys {label} for {rules.money(cost)}.")
    c.pass_time(2)


def do_sell(w, a, c):
    it, who = item(w, a.target), person(w, a.to)
    if not it or it["holder_type"] != "player" or not who:
        c.fact("There is nobody here to sell that to.")
        return
    w.set("for_sale", dict(item=it["id"], npc=who["id"], copper=a.copper, turn=w.turn))
    c.addressed.append(who["id"])
    c.fact(f"You offer {sim.label(who)} the {it['name']}{' for ' + rules.money(a.copper) if a.copper else ''}.")
    c.line(f"{w.me['name']} offers to sell {who['name']} the {it['name']}{' for ' + rules.money(a.copper) if a.copper else ', and waits for a price'}.")
    c.pass_time(1)


def _to_eat(w, what):
    """Food or drink of the player's own, by plain name or just as something to eat."""
    kind, want = _any_kind(what), _words(what)
    own = [i for i in manifest.carried(w) + [i for i in manifest.items_at(w, w.here) if i["owner"] in ("", "player")] if i["kind"] in ("food", "drink")]
    named = [i for i in own if want and want <= _words(i["name"])]
    return (named or [i for i in own if kind and i["kind"] == kind and "raw" not in J(i["tags"])] or [None])[0]


def do_drink(w, a, c):
    water.drink(w, a, c)


def do_fill(w, a, c):
    water.fill(w, a, c)


def do_pour(w, a, c):
    water.pour(w, a, c)


def do_catch_rain(w, a, c):
    water.catch_rain(w, a, c)


def do_eat(w, a, c):
    it = item(w, a.target)
    if it and (water.is_sold(it) or it.get("litres")):
        water.drink(w, a, c)
        return
    if not it and _plain(w, a.target):
        it = _to_eat(w, a.target)
        if not it:
            c.fact(f"You have nothing of that kind with you to eat or drink ({_plain(w, a.target)})." + _wares(w))
            return
    if not it or it["kind"] not in ("food", "drink", "remedy"):
        c.fact("That is not something to eat or drink.")
        return
    tags, me = J(it["tags"]), w.me
    me["hunger"] = max(0, me["hunger"] - (38 if "hot" in tags else 30 if "food" in tags else 5))
    water.fed(w, me, it)
    if "hot" in tags or "spirit" in tags:
        me["cold"] = max(0, me.get("cold", 0) - 25)
    w.set("player", me)
    w.x("UPDATE items SET qty=qty-1 WHERE id=?", it["id"])
    wild.eat_effect(w, it, c)
    c.fact(f"You finish the {it['name']}.")
    c.pass_time(10 if "food" in tags else 5)


def reach_tags(w):
    return {t for i in manifest.carried(w) + manifest.items_at(w, w.here) for t in J(i["tags"])}


def do_work(w, a, c):
    minutes = a.minutes or 180
    minutes = max(30, min(minutes, 600))
    hired = jobs.meant(w, a)
    if hired:
        jobs.do(w, a, hired, c)
        return
    if re.fullmatch(r"h\d+", a.target) or not a.target and not a.detail and w.here != "shop":
        open_ = [x for x in jobs.view(w) if x.startswith("h")]
        c.fact("Nobody has offered you work to do here." + (f" There is this: {'; '.join(x.split(' = ', 1)[1] for x in open_)}." if open_ else ""))
        return
    if a.target == "shop" or not a.target and not a.detail:
        if w.here != "shop":
            c.fact("The woodshop's work is done in the woodshop.")
            return
        if not w.get("shop_hand", True):
            c.fact("You are not one of the shop's hands. That is for Odrun Pask to say." if w.npc("odrun")["known_name"] else "You are not one of the shop's hands.")
            return
        before = c.minutes
        c.pass_time(minutes, "work")
        done = c.minutes - before
        r = c.roll("shopwork", "woodwork", 10, "The shop's work")
        craft.dull(w, done / 60)
        craft.bench_hours(w, done / 60, 10, c, r, "woodwork")
        feats.saw(w, c, "shopwork", r, hours=done / 60)
        w.set("wages_due", round(w.get("wages_due", 0) + 40 * done / 480, 2))
        c.fact(f"You do {done / 60:.1f} hours of ordinary shop work at the bench. It goes {'very well' if r['margin'] >= 5 else 'well enough' if r['ok'] else 'badly, with a piece spoiled and done again'}.")
        return
    j = None
    if a.target.startswith("j") and a.target[1:].isdigit():
        j = w.one("SELECT * FROM projects WHERE id=? AND status='open'", int(a.target[1:]))
    if not j:
        j = _start(w, a, c)
    if not j:
        return
    if j["place"] != w.here:
        c.fact(f"The {j['name']} is at {w.place(j['place'])['name']}.")
        return
    lack = [t for t in J(j["tools"]) if t not in reach_tags(w)]
    if lack:
        c.fact(f"You cannot go on with the {j['name']} here: nothing to {', '.join(lack)} with.")
        return
    glow = fires.light(w)
    if glow == 0:
        c.fact("It is too dark to work without a light.")
        return
    minutes = min(minutes, max(5, glow)) if glow else minutes  # no longer than the fire lasts
    rec = w.one("SELECT * FROM recipes WHERE id=?", j["recipe"])
    guide = None if rec["known"] else craft.teacher(w, rec)
    if guide:  # they stay by you while they are showing you
        w.x("UPDATE npcs SET held_until=? WHERE id=?", w.minute + minutes, guide["id"])
        c.addressed.append(guide["id"])
    j["dc"] = rec["dc"] if rec["known"] or guide else rec["dc_unknown"]
    skill, others = crafts.of_rec(w, rec, j["material"])
    was, start, pace = craft.before(w), c.minutes, 1.25 if a.careful else 1
    r = c.roll("craft", skill, j["dc"], j["name"].capitalize())
    speed, q = (1.25, 1) if r["margin"] >= 5 else (1, 0) if r["ok"] else (.5, -1)
    c.pass_time(int(max(10, min(minutes, (j["hours"] - j["done"]) * 60 * pace / speed + 1))), "work")
    spent = (c.minutes - start) / 60
    gain = spent * speed
    if r["margin"] <= -8:
        gain, q = -j["done"] * .5, -2
        c.fact(f"Something goes wrong with the {j['name']}: {'a split' if skill in ('woodwork', 'bonework') else 'it is spoiled'}, and half of what was done has to be done again.")
    craft.worked(w, j["id"], spent, was, a.careful, skill in crafts.CUTS)
    craft.bench_hours(w, spent, j["dc"], c, r, skill, others)
    craft.study(w, rec, spent * (1 if guide else .35 if r["ok"] else .2), c)
    done = max(0, min(j["hours"], j["done"] + gain / pace))
    j["quality"] += q
    w.x("UPDATE projects SET done=?,quality=? WHERE id=?", round(done, 2), j["quality"], j["id"])
    if done >= j["hours"] - .05:
        t = craft.finish(w, j, rec, j["quality"], c)
        name = craft.named(t, j["output"])
        w.x("UPDATE projects SET status='done' WHERE id=?", j["id"])
        form = gear.form_of(j["output"])
        if form in gear.BATCH:
            name = craft.named(t, form)
        eaten = skill == "cooking" and not set(gear.words(j["output"])) & crafts.NOT_EATEN
        iid = make_item(w, name, "food" if eaten else "part" if parts.split(j["output"]) else "made", ["food"] if eaten else ["cut", "carve"] if form == "knife" else ["cut", "split"] if form == "axe" else [form] if form else [j["material"]] if j["material"] else [], "place", w.here, "", j["material"], j["owner"], f"{craft.TIERS[t]} work, by {w.me['name']}")
        w.set("worth", {**w.get("worth", {}), str(iid): dict(tier=t, kind=j["output"], plain=craft.plain_price(w, j), parts=j["parts"], maker=w.me["name"])})
        gear.forge(w, iid, j["output"], t, j["material"], w.get("heads", {}).get(str(j["id"])), shaft=w.get("shafts", {}).get(str(j["id"])), parts=j["parts"])
        n = gear.BATCH.get(form, 1)
        w.x("UPDATE items SET qty=? WHERE id=?", n, iid)
        into_hands(w, w.one("SELECT * FROM items WHERE id=?", iid), n)
        c.fact(f"The {j['output']} is finished{f': {n} of them' if n > 1 else ''}. It is {craft.TIERS[t]} work." + (" It was made from the shop's stock, so it is the shop's." if j["owner"] == "odrun" else ""))
        c.line(f"{w.me['name']} finishes the {j['output']}. Anyone can see it is {craft.TIERS[t]} work.")
        craft.renown(w, name, t)
        if j["owner"] == "odrun":
            w.set("wages_due", round(w.get("wages_due", 0) + 40 * j["hours"] / 8 * craft.WAGE[t], 2))
    else:
        c.line(f"{spent:.1f} hours have gone by since then, with {w.me['name']} working at the {j['name']} the whole while. It is about {round(10 * done / j['hours']) * 10}% done and {'going well' if r['margin'] >= 5 else 'coming along' if r['ok'] else 'going badly'}.")
        c.fact(f"You put {spent:.1f} hours into the {j['name']}. It is {'going well' if r['margin'] >= 5 else 'coming along' if r['ok'] else 'fighting you'}; about {max(.5, round((j['hours'] - done) * 2) / 2):g} hours remain.")
    if not rec["known"]:
        c.fact(f"{sim.label(guide)} shows you as you go. You are" if guide else "You are working it out for yourself, and are") 
        c.facts[-1] += f" {'nowhere near' if craft.grasp(w, rec) < .25 else 'some way towards' if craft.grasp(w, rec) < .6 else 'close to'} knowing how this is properly made."


def _tagged(w, i, tag):
    return i["kind"] in ("material", "made", "part") and tag in J(i["tags"])


def _named(w, i, tag):
    """Raw stuff that is only called by the name of the material: few of the world's things have it written on them."""
    raw = i["kind"] == "material" or i["kind"] in ("food", "remedy") and crafts.word(tag) == "cooking"
    return raw and not bodies.set_of(w, i) and bool(set(gear.words(tag)) & set(gear.words(f"{i['name']} {i['material'] or ''}")))


def gather(w, needs, name, c, but=0, take=True):
    """Find the stock for a piece of work: ([(item, how much)], whose it is), or (None, ...) with the reason told. but: a thing that is not to be used."""
    picked, owner = [], "player"
    for tag, n in needs.items():
        have = next((L for L in ([i for i in manifest.carried(w) + manifest.items_at(w, w.here) if fits(w, i, tag) and i["name"] != "larch baulk" and i["id"] != but] for fits in (_tagged, _named)) if L), [])
        if not w.get("shop_hand", True):
            have = [i for i in have if i["owner"] != "odrun"]
        have.sort(key=lambda i: (i["kind"] == "made", i["owner"] != "player"))  # your own wood first, and never a finished thing while there is wood
        if sum(i["qty"] for i in have) < n:
            c.fact(f"You need {n:g} {tag} for a {name}, and there is not enough here.")
            return None, owner
        for i in have:
            use = min(n, i["qty"])
            picked.append((i, use))
            n -= use
            if n <= 0:
                break
    if take:
        for i, use in picked:
            w.x("UPDATE items SET qty=qty-? WHERE id=?", use, i["id"])
    return picked, owner


def _start(w, a, c):
    rec = craft.method(w, a.target, a.detail, a)
    if not rec:
        c.fact("It is not clear what you mean to make.")
        return None
    if rec["id"].startswith("fit-"):
        parts.fit(w, rec["id"][4:], a.parts, a.detail, a.careful, c)
        return None
    if not crafts.forge(w) and parts.metal(rec["name"]) and (parts.split(rec["name"]) or parts.METALS.search(rec["materials"])) and "head" not in rec["materials"] and not any(x in rec["materials"] for x in gear.WOODS):
        c.fact(f"Making a {rec['name']} is smith's work: it wants a forge, and there is none here. You would have to go to one, buy one, have one made or come by one.")
        return None
    skill, _ = crafts.of_rec(w, rec) if J(rec["materials"]) else crafts.of(rec["output"], [], a.skill)
    if skill == "metalwork" and not crafts.forge(w):
        c.fact("Metal is worked at a forge, and there is none here.")
        return None
    name, tools = rec["name"], J(rec["tools"])
    lack = [t for t in tools if t not in reach_tags(w)]
    if lack:
        c.fact(f"You have not the tools for a {name} here: nothing to {', '.join(lack)} with.")
        return None
    stock = item(w, a.target)  # a finished thing they mean to make something else out of
    if stock and stock["kind"] == "material" and J(stock["tags"]):  # raw stock is counted out in the usual way
        rec, stock = rec if J(rec["materials"]) else {**rec, "materials": json.dumps({J(stock["tags"])[0]: 1})}, None
    needs = {t: n for t, n in J(rec["materials"]).items() if not stock or t not in alter.of_it(stock)}
    if not J(rec["materials"]) and not stock:
        like = alter.known_by(w, alter._noun(name))
        c.fact(f"A new {name} has to be made out of something." + (f" To change the {like['name']} you have is to alter that one, and leaves you with one." if like else " Say what you mean to use."))
        return None
    if stock:
        if bodies.set_of(w, stock):
            c.fact(f"The {stock['name']} is all the bones of one animal. Say which of them you mean to use.")
            return None
        if stock["kind"] != "material" and alter._refuse(w, stock) or carry.within(w, stock["id"]):
            c.fact("There are things in it." if carry.within(w, stock["id"]) else f"The {stock['name']} is not something you can use up for that.")
            return None
        if not J(rec["materials"]):  # the next one will want one like it
            rec = {**rec, "materials": json.dumps({alter.stuff(stock): 1})}
    picked, owner = gather(w, needs, name, c, stock["id"] if stock else 0, take=False)
    if picked is None:
        return None
    if stock:
        picked.insert(0, (stock, 1))
    if fires.light(w) == 0:  # before anything is cut into
        c.fact("It is too dark to work without a light.")
        return None
    craft.keep(w, rec)
    if a.skill in crafts.ALL and rec["id"] not in w.get("crafts", {}):
        w.set("crafts", {**w.get("crafts", {}), rec["id"]: a.skill})  # looked at only if what it is made of does not tell
    for i, use in picked:
        w.x("UPDATE items SET qty=qty-? WHERE id=?", use, i["id"])
        if i["owner"] == "odrun":
            owner = "odrun"
        if i["slot"] == "worn":
            c.fact(f"You take off the {i['name']} and cut into it.")
    jid = w.x("INSERT INTO projects(name,recipe,hours,dc,tools,output,material,place,owner) VALUES(?,?,?,?,?,?,?,?,?)", name, rec["id"], rec["hours"], rec["dc"], rec["tools"], rec["output"],
              next((t for t in J(rec["materials"]) if t in gear.WOODS), next(iter(J(rec["materials"])), "")), w.here, owner).lastrowid
    w.set("stock_of", {**w.get("stock_of", {}), str(jid): [[i["id"], u] for i, u in picked]})
    for i, _ in picked:  # what each part was like goes into the whole
        key = "heads" if {"head", "axehead"} & set(J(i["tags"])) else "shafts" if str(i["id"]) in w.get("gear", {}) else None
        if key:
            w.set(key, {**w.get(key, {}), str(jid): gear.of(w, i)})
            craft.fitted(w, jid, rec["output"], key == "heads", i)
    using = ", ".join(f"{u:g} {i['name']}" for i, u in picked) or "what is to hand"
    c.fact(f"You start on a {name}, using {using}." + ("" if rec["known"] or craft.teacher(w, rec) else " You have never been shown how, and are guessing."))
    if picked:
        used, known = [i for i, _ in picked], w.get("graded", {})
        skill, _ = crafts.of_rec(w, rec, w.val("SELECT material FROM projects WHERE id=?", jid))
        stuff = crafts.WORD[skill]
        levels = [known[str(i["id"])] for i in used if i["kind"] == "material" and str(i["id"]) in known]
        if levels:  # how good it is was settled long before anybody chose it
            craft.known_stuff(w, jid, stuff, min(levels), c)
        else:
            craft.choose_wood(w, jid, a.careful, c, stuff, skill)
    return w.one("SELECT * FROM projects WHERE id=?", jid)


def do_fit(w, a, c):
    ids = [x for x in [a.target, *a.parts] if x]
    its = [i for i in (item(w, x) for x in ids) if i]
    thing = parts.thing_in(a.detail) or next((parts.split(i["name"])[0] for i in its if parts.split(i["name"]) and parts.split(i["name"])[0]), "")
    if not thing:
        c.fact("It is not clear what the parts are to be fitted into.")
        return
    parts.fit(w, thing, ids, a.detail, a.careful, c)


def do_kindle(w, a, c):
    fires.kindle(w, a, c)


def do_take_apart(w, a, c):
    j = w.one("SELECT * FROM projects WHERE id=? AND status='open'", int(a.target[1:])) if re.fullmatch(r"j\d+", a.target) else None
    if j:
        fires.drop(w, j, c)
        return
    it = item(w, a.target)
    if not it:
        c.fact("There is no such thing within reach.")
        return
    parts.apart(w, it, c)


def do_alter(w, a, c):
    it = item(w, a.target)
    if not it:
        c.fact("There is no such thing within reach to alter.")
        return
    if it["kind"] == "material" and not parts.split(it["name"]) and not it["name"].startswith("broken "):  # raw stock is not altered: something is made of it
        if a.detail.strip():
            do_work(w, a, c)
        else:
            c.fact(f"It is not clear what you mean to make of the {it['name']}.")
        return
    new = alter.called(it, a.detail)
    was = gear.form_of(alter.plain(it["name"]))
    if gear.form_of(new) != was or gear.form_of(a.detail) not in (None, was):  # not the same kind of thing any more
        do_work(w, a, c)
        return
    alter.alter(w, it, a, c)


STONE = re.compile(r"\b(whet|grind|oil|sharpening |honing )stone\b")


def _dull(w, things):
    """Those among them with an edge that could be keener."""
    out = []
    for i in things:
        g = w.get("gear", {}).get(str(i["id"])) or {}
        if gear.takes_edge(i["name"]) or craft.EDGED & set(J(i["tags"])):
            if g.get("keen", w.get("edge", 40)) < 95:
                out.append(i)
    return out


def _keen(w, things):
    w.set("edge", 100)
    for i in things:
        gear.dull(w, i, 0)
        g = w.get("gear", {}).get(str(i["id"]))
        if g and gear.form_of(i["name"]):
            g["keen"] = 100
            gear.put(w, i["id"], g)


def do_sharpen(w, a, c):
    who = person(w, a.to) if a.to else None
    if who:
        _have_sharpened(w, who, a, c)
        return
    here = manifest.carried(w) + manifest.items_at(w, w.here)
    if w.here not in ("shop", "smithy") and not any(STONE.search(i["name"].lower()) for i in here):
        by = next((n for n in w.present() if gear.grinder(n) and not asleep(n)), None)
        c.fact("There is no stone here to sharpen on." + (f" {sim.label(by).capitalize()} does such work, for pay." if by else ""))
    elif not reach_tags(w) & craft.EDGED and not any(gear.takes_edge(i["name"]) for i in here):
        c.fact("There is nothing here with an edge to sharpen.")
    elif w.get("edge", 40) >= 95 and not _dull(w, here):
        c.fact("They are as keen as they will go already.")
    else:  # one go at the stone does every tool within reach
        c.pass_time(max(20, min(a.minutes, 60)), "work")
        _keen(w, manifest.carried(w) + [i for i in manifest.items_at(w, w.here) if str(i["id"]) in w.get("gear", {})])
        c.fact("You put a keen edge on the tools. It will last about five hours of work.")


def _have_sharpened(w, who, a, c):
    """Paying somebody whose work it is. They do everything handed to them in one go, for one price."""
    name, me, own, price = sim.label(who), w.me, manifest.carried(w), gear.grinding(who)
    c.addressed.append(who["id"])
    if not gear.grinder(who):
        c.fact(f"{name} does not do that kind of work.")
    elif asleep(who):
        c.fact(f"{name} is asleep.")
    elif not any(gear.takes_edge(i["name"]) or craft.EDGED & set(J(i["tags"])) for i in own):
        c.fact("You have nothing with you that has an edge to sharpen.")
    elif not _dull(w, own):
        c.fact("What you have is as keen as it will go already.")
    elif 0 < a.copper < price or me["coin"] < price:
        c.fact(f"{name} asks {rules.money(price)} for it. You have {rules.money(me['coin'])}.")
    else:
        me["coin"] -= price
        w.set("player", me)
        w.x("UPDATE npcs SET coin=coin+? WHERE id=?", price, who["id"])
        c.line(f"{me['name']} hands over what is dull to {who['name']} and pays {rules.money(price)} to have it sharpened.")
        c.pass_time(20, "idle")
        if c.seen.cut:
            return
        _keen(w, own)
        c.fact(f"{name} puts a keen edge on what you handed over, for {rules.money(price)}. You have {rules.money(w.me['coin'])} left. It will last about five hours of work.")


def do_wait(w, a, c):
    m, before = max(5, min(a.minutes or 10, 720)), c.minutes
    c.pass_time(m, "idle")
    if c.minutes - before >= 20:
        c.fact(f"{c.minutes - before} minutes go by.")


def do_sleep(w, a, c):
    me = w.me
    if me["fatigue"] < 25 and not a.minutes:
        c.fact("You are not tired enough to sleep.")
        c.pass_time(20)
        return
    m = a.minutes or int(max(240, min(600, me["fatigue"] * 5.2)))
    if w.here not in ("loft",) and not w.place(w.here)["indoor"]:
        c.fact("You lie down where you are, on the ground.")
    w.set("asleep", True)
    before = c.minutes
    c.pass_time(min(m, 720), "sleep", True)
    w.set("asleep", False)
    if c.seen.cut in ("dead", "rescued"):
        return
    c.fact(f"You slept {(c.minutes - before) / 60:.1f} hours. It is {rules.stamp(w, w.minute)}. Weather: {rules.weather_words(w, w.minute, w.get('weather'))}.")
    me = w.me
    if me.get("stage", -1) >= 0:
        c.fact("You wake with a pounding head, short of breath, and very unwilling to move.")
    w.set("long_gap", c.minutes)


def do_attempt(w, a, c):
    skill = a.skill if a.skill != "none" else "labour"
    minutes, by = max(2, min(a.minutes or 10, 240)), person(w, a.to) if a.to else None
    by = None if by and asleep(by) else by
    level = crafts.level_of(w, by, skill) if by else None
    better = level is not None and level > w.me["skills"].get(skill, 0)
    if by:
        c.addressed.append(by["id"])
        w.x("UPDATE npcs SET held_until=MAX(held_until,?) WHERE id=?", w.minute + minutes + 10, by["id"])
    before = c.minutes
    c.pass_time(minutes, "work" if skill == "labour" else "idle")
    if c.seen.cut:
        return
    r = c.roll("attempt", skill, rules.DIFFICULTY[a.difficulty], a.detail.capitalize() or "The attempt", spent=c.minutes - before if better else 0, taught=(1.25 if level >= craft.MASTER else 1) if better else 0)
    if by:
        c.fact(f"{sim.label(by)} works at it beside you and shows you how it is done." if better else f"{sim.label(by)} is beside you, and knows no more of {skill} than you do.")
    how = "cleanly, better than you hoped" if r["margin"] >= 5 else "it comes off" if r["ok"] else "it nearly comes off, but does not" if r["margin"] >= -3 else "it goes plainly wrong"
    c.fact(f"You try: {a.detail}. Result: {how}.")
    if r["margin"] <= -8 and skill in ("footing", "labour"):
        me = w.me
        me["fatigue"] = min(100, me["fatigue"] + 15)
        w.set("player", me)
        c.fact("You hurt yourself a little doing it: a wrench, not a break.")
    if r["ok"] and skill in ("notice", "fieldcraft", "timber"):
        _details(w, c, max(0, r["margin"] // 2))


def do_hold_flame_low(w, a, c):
    if "flame" not in {t for i in manifest.carried(w) for t in J(i["tags"])}:
        c.fact("You have no naked flame to hold.")
        return
    c.fact(sim.flame_test(w, w.here) or "You hold the flame down close to the ground. It burns there just as it does at your chest.")
    c.pass_time(2)


# ------------------------------------------------------------ fighting, hunting, mending
def do_catch(w, a, c):
    wild.catch(w, a, c)


def do_attack(w, a, c):
    held = item(w, a.target)
    if held and held["kind"] == "animal":
        wild.dispatch(w, held, c)
        return
    it = item(w, a.weapon)
    form = gear.of(w, it)["form"] if it else None
    if form in gear.BATCH:  # an arrow named instead of the bow: look for the bow
        bow = next((i for i in manifest.carried(w) if gear.SHOTS.get(gear.form_of(i["name"])) == form), None)
        it, form = (bow, gear.form_of(bow["name"])) if bow else (it, form)
    shot = None
    if form in gear.SHOTS:
        shots = [i for i in manifest.carried(w) if gear.form_of(i["name"]) == gear.SHOTS[form] and i["cond"] > 0]
        shot = max(shots, key=lambda i: bool(gear.of(w, i).get("tip")), default=None)
        if not shot:
            c.fact(f"You have no {gear.SHOTS[form]}s for the {it['name']}.")
            return
    if it and it["holder_type"] != "player":
        got = into_hands(w, it, 1)
        it = w.one("SELECT * FROM items WHERE id=?", got) if got else None
    k = wild.quarry(w)
    who = person(w, a.target)
    if a.target == "q" or (k and not who):
        if not k:
            c.fact("There is nothing here to aim at.")
            return
        wild.shoot(w, k, it, shot, c)
    elif not who:
        c.fact("There is nobody here of that name to strike.")
        return
    elif who["age"] < 16:
        c.fact("That is a child. You do not do it.")
        return
    else:
        c.addressed.append(who["id"])
        for s in harm.strike(w, "player", who["id"], it, a.to_kill, c, shot, 5, a.detail):
            c.fact(s)
            c.line(s.replace("You hit", f"{w.me['name']} hits").replace("You miss", f"{w.me['name']} misses").replace(sim.label(who), who["name"]).replace("your hand", "their hand"))
        c.pass_time(1)
    if shot:
        spent = rules.rng(w, "shot", w.get("rolls", 0)).random() < .4
        if spent:
            w.x("UPDATE items SET qty=qty-1 WHERE id=?", shot["id"])
            c.fact(f"The {shot['name']} is lost or broken.")


def do_hunt(w, a, c):
    wild.hunt(w, a, c)


def do_gather(w, a, c):
    wild.gather(w, a, c)


def do_butcher(w, a, c):
    it = item(w, a.target) or next((i for i in manifest.carried(w) + manifest.items_at(w, w.here) if i["kind"] == "carcass"), None)
    if it and it["kind"] == "animal":
        wild.dispatch(w, it, c)
        it = item(w, f"i{it['id']}")
    wild.butcher(w, it, c, a.detail)


def do_cook(w, a, c):
    it = item(w, a.target) or next((i for i in manifest.carried(w) + manifest.items_at(w, w.here) if "raw" in J(i["tags"])), None)
    if it and it.get("litres"):
        water.boil(w, it, c)
        return
    wild.cook(w, it, c)


def do_tend(w, a, c):
    who = person(w, a.target) or person(w, a.to)
    it = item(w, a.weapon)
    good, bad = wild.remedy(w, it)
    c.pass_time(10)
    if c.seen.cut in ("dead", "rescued"):
        return
    patient = who["id"] if who else "player"
    c.fact(harm.tend(w, patient, "player", good, c))
    if it and it["kind"] in ("remedy", "material", "food"):
        w.x("UPDATE items SET qty=qty-1 WHERE id=?", it["id"])
    if bad:
        harm.add_poison(w, patient, bad)
    if who:
        c.addressed.append(who["id"])
        c.line(f"{w.me['name']} tends {who['name']}'s wound.")


def do_coat(w, a, c):
    wild.coat(w, item(w, a.target), item(w, a.weapon), c)


# ------------------------------------------------------------ what villagers do with things
def _hand_over(w, npc, ref, c=None):
    """Move an item or a piece of stock from a villager to the player, or do them a piece of work. False if it cannot be done."""
    if ref.startswith("fit:"):
        return parts.fitted_by(w, npc, ref[4:], c)
    if ref.startswith("p:"):
        p = next((r for r in wares.at(w, npc["place"]) if r["id"] == ref[2:] and r["stock"] > 0 and r["kind"] != "service"), None)
        if not p:
            return False
        w.x("UPDATE prices SET stock=stock-1 WHERE id=?", p["id"])
        _deliver(w, p["name"], p["kind"], J(p["tags"]), p["material"], c or Ctx(w), 1, npc["name"] if p["kind"] == "part" else "")
        return p["name"]
    if ref.startswith("i") and ref[1:].isdigit():
        it = w.one("SELECT * FROM items WHERE id=? AND owner=? AND qty>0 AND kind<>'fixture' AND ((holder_type='npc' AND holder_id=?) OR (holder_type='place' AND holder_id=?))",
                   int(ref[1:]), npc["id"], npc["id"], npc["place"])
        if not it:
            return False
        w.x("UPDATE items SET owner='player', rest_type=NULL, qty=qty WHERE id=?", it["id"])
        it = w.one("SELECT * FROM items WHERE id=?", it["id"])
        if not into_hands(w, it, 1):
            move_item(w, it, "place", w.here, "", 1)
        return it["name"]
    return False


def goods_of(w, npc):
    """What this person could part with here: [(ref, label)]. Used in their own prompt only."""
    out = [(f"i{i['id']}", manifest.qty(i)) for i in w.all("SELECT * FROM items WHERE owner=? AND qty>0 AND kind<>'fixture' AND ((holder_type='npc' AND holder_id=?) OR (holder_type='place' AND holder_id=?))", npc["id"], npc["id"], npc["place"])]
    keepers = {"joss": "berta", "colm": "hetty"}
    for p in (r for r in wares.at(w, npc["place"]) if r["seller"] in (npc["id"], keepers.get(npc["id"], "-")) and r["stock"] > 0 and r["kind"] != "service"):
        out.append((f"p:{p['id']}", f"{p['name']}, usually {rules.money(p['copper'])}"))
    for t in parts.begun(w)[1]:
        if people.can_make(w, npc, t) is not None:
            out.append((f"fit:{t}", f"the work of fitting the parts they have into a {t}"))
    if water.offered(w, npc):
        out.append(("water", "a drink of your own water, for somebody dry"))
    return out


def deed(w, npc, r, c=None):
    """Carry out what a villager means to do, if it is really possible. Returns (visible line or '', note for the villager)."""
    me, name = w.me, sim.label(npc)
    to_player = r.deed_to.strip().lower() in ("player", me["name"].lower(), "")
    if r.deed == "none":
        return "", ""
    allowed = dict(goods_of(w, npc))
    c = c or Ctx(w)
    if r.deed in ("strike", "strike_to_kill"):
        other = None if to_player else person(w, r.deed_to)
        if not to_player and (not other or other["id"] == npc["id"]):
            return "", "They are not within your reach."
        it = w.one("SELECT * FROM items WHERE id=? AND holder_type='npc' AND holder_id=? AND qty>0", int(r.deed_ref[1:]) if r.deed_ref[1:].isdigit() else -1, npc["id"]) or harm.in_hand(w, npc["id"])
        if to_player:
            was = w.get("foe") or {}
            began = was.get("began", False) if was.get("npc") == npc["id"] else w.get("struck") == f"{rules.day(w.minute)}:player:{npc['id']}"
            w.set("foe", dict(npc=npc["id"], turn=w.turn, kill=r.deed == "strike_to_kill", began=began))  # began: it was the player who started it
        said = harm.strike(w, npc["id"], "player" if to_player else other["id"], it, r.deed == "strike_to_kill", c)
        return " ".join(said), "You have just done this: " + " ".join(said)
    if r.deed in ("show_self", "ask_to_bed"):
        other = None if to_player else person(w, r.deed_to)
        if not to_player and not other:
            return "", "They are not here."
        return looks.come_forward(w, npc, r.deed, other)
    if r.deed == "go_with":
        return looks.go_with(w, npc, c)
    if r.deed == "tend_wound":
        who = "player" if to_player else (person(w, r.deed_to) or {}).get("id")
        if who and harm.load(w, who)["wounds"]:
            has = {t for i in w.all("SELECT tags FROM items WHERE owner=? AND qty>0", npc["id"]) for t in J(i["tags"])}
            said = harm.tend(w, who, npc["id"], 2 if "salve" in has or "herbs" in npc["roles"] else 0)
            c.pass_time(10)
            return f"{name} sees to it. {said}", f"You have seen to the wound. {said}"
    if r.deed == "name_plant" and to_player:
        s = w.get("shown") or {}
        it = w.one("SELECT * FROM items WHERE id=?", s.get("item", -1)) if s.get("npc") == npc["id"] and w.turn - s.get("turn", -9) <= 2 else None
        x = wild.plant_of(w, it)
        if x and not x["known"] and wild.knows_plants(npc):
            wild.learn_plant(w, x)
            return f"{name} knows it: {x['name']}.", f"You have told {me['name']} that it is {x['name']}, {wild.USE[x['use']]}. Say so in your own way, with whatever warning you would give."
    if r.deed == "take_order" and to_player:
        return people.take_order(w, npc, r.deed_ref, r.deed_copper)
    if r.deed == "take_best_order" and to_player:
        return people.take_order(w, npc, r.deed_ref, r.deed_copper, True)
    if r.deed == "offer_work" and r.job and to_player:
        return jobs.offer(w, npc, r.job, allowed)
    if r.deed == "take_on" and npc["id"] == "odrun" and to_player and not w.get("shop_hand", True):
        w.set("shop_hand", True)
        return f"{name} will have you in the shop.", f"You have taken {me['name']} on as a hand in the shop, at the usual 40 copper a day."
    if r.deed == "give_item" and r.deed_ref == "water" in allowed:
        return water.spare(w, npc) if to_player else ("", "")
    if r.deed == "give_item" and r.deed_ref in allowed:
        if to_player:
            got = _hand_over(w, npc, r.deed_ref)
            return (f"{name} gives you the {got}.", f"You have given {me['name']} the {got}.") if got else ("", "You could not give that.")
        other = person(w, r.deed_to)
        if other and r.deed_ref.startswith("i"):
            it = w.one("SELECT * FROM items WHERE id=?", int(r.deed_ref[1:]))
            w.x("UPDATE items SET holder_type='npc',holder_id=?,slot='right hand',owner=?,rest_type=NULL,inside=0 WHERE id=?", other["id"], other["id"], it["id"])
            return f"{name} hands {sim.label(other)} the {it['name']}.", f"You have given {other['name']} the {it['name']}."
    if r.deed == "offer_for_sale" and r.deed_ref in allowed and r.deed_copper > 0 and to_player:
        label = allowed[r.deed_ref].split(", usually")[0]
        w.x("UPDATE offers SET open=0 WHERE npc_id=? AND ref=?", npc["id"], r.deed_ref)
        w.x("INSERT INTO offers(npc_id,ref,label,copper,minute) VALUES(?,?,?,?,?)", npc["id"], r.deed_ref, label, r.deed_copper, w.minute)
        if r.deed_ref.startswith("fit:"):
            return f"{name} will fit the parts you have into a {r.deed_ref[4:]} for {rules.money(r.deed_copper)}.", f"You have named a price for the work: {rules.money(r.deed_copper)}. It is done and paid for when they say yes."
        return f"{name} will let you have the {label} for {rules.money(r.deed_copper)}.", f"You have named a price: {rules.money(r.deed_copper)} for the {label}."
    if r.deed == "give_coin" and 0 < r.deed_copper <= npc["coin"] and to_player:
        me["coin"] += r.deed_copper
        w.set("player", me)
        w.x("UPDATE npcs SET coin=coin-? WHERE id=?", r.deed_copper, npc["id"])
        return f"{name} gives you {rules.money(r.deed_copper)}.", f"You have given {me['name']} {rules.money(r.deed_copper)}."
    if r.deed == "buy_item":
        s = w.get("for_sale") or {}
        it = w.one("SELECT * FROM items WHERE id=? AND holder_type='player'", s.get("item", -1))
        # a villager may accept the asking price or, if none was named, pay what they say; anything else is only talk
        price = s.get("copper") or r.deed_copper
        if it and s.get("npc") == npc["id"] and w.turn - s.get("turn", -9) <= 2 and 0 < price <= npc["coin"] and r.deed_copper >= price:
            for i in carry.within(w, it["id"]):  # only the thing itself was sold
                move_item(w, i, "place", w.here, "")
            iid = move_item(w, it, "npc", npc["id"], "pack", 1)
            w.x("UPDATE items SET owner=? WHERE id=?", npc["id"], iid)
            owed = price
            if it["owner"] == "odrun":
                w.set("wages_due", max(0, w.get("wages_due", 0) - price))
            me["coin"] += owed
            w.set("player", me)
            w.x("UPDATE npcs SET coin=coin-? WHERE id=?", price, npc["id"])
            w.set("for_sale", None)
            return f"{name} takes the {it['name']} and pays you {rules.money(price)}.", f"You have bought the {it['name']} for {rules.money(price)}."
    if r.deed == "teach" and to_player:
        rec = w.one("SELECT * FROM recipes WHERE id=? AND known=0", r.deed_ref.removeprefix("r:"))
        skill = w.get("skilled", {}).get(npc["id"], "")
        if rec and craft.can_teach(w, npc, rec):
            if not craft.ready(w, rec):
                return "", f"{me['name']}'s hands are not ready for a {rec['name']}, and you both know it. Do not write that you teach it. You may say what they should practise first."
            key, what, note = rec["id"], rec["name"], rec["note"]
        elif skill and not rec:
            key, what, note = f"thing:{skill}", skill, ""
        else:
            return "", "That is not something you can teach."
        w.set("lessons", {**w.get("lessons", {}), key: npc["id"]})
        return (f"{name} is willing to show you how to make a {what}. You will learn it by making one with {name} beside you.",
                f"You have agreed to show {me['name']} how to make a {what}, by standing over them while they make one. Nothing is made yet. {note}")
    if r.deed == "tell_of_someone" and r.someone:
        return "", people.told_of(w, npc, r.someone)
    return "", "What you meant to do with your hands was not possible just now, so do not write that you did it."
