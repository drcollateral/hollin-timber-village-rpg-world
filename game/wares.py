"""Where goods can be had, and helping oneself to them. A thing is sold at the place it is priced at; and if that is a town, also in whichever house of the town is its seller's own."""
import json
import re
from collections import Counter

from . import carry, owners, rules, sim, social, vectors
from .db import asleep

PLAIN = {"the", "a", "of", "and", "house", "hut", "old", "new", "room", "in", "at", "on", "by", "s"}


def _words(s):
    return {x.rstrip("s") for x in re.findall(r"[a-z]+", (s or "").lower())} - PLAIN


def _their_own(w, n, p):
    """Whether this house is where they live or work: by their home, by their day, or by its name."""
    plans = [n["sched"], n["rest_sched"], *(v["sched"] for v in json.loads(n["variants"] or "[]"))]
    return p["id"] == n["home"] or any(re.search(rf"(^|;)\s*[\d:.]+ {re.escape(p['id'])}\b", t or "") for t in plans) or bool(_words(p["name"]) & (_words(" ".join(n["name"].split()[1:])) | _words(n["trade"])))


def _town_goods(w, p):
    """What is priced at the town a house stands in, with its seller. Hollin's shops have always had their own prices."""
    if not p["indoor"]:
        return []
    near = [x for x in w.near(.5, p["id"]) if x != p["id"] and not w.place(x)["indoor"] and w.place(x)["kind"] in ("town", "village", "hamlet")]
    rows = w.all("SELECT * FROM prices WHERE place IN (SELECT value FROM json_each(?)) ORDER BY rowid", json.dumps(near))
    return [(r, n) for r in rows if (n := w.npc(r["seller"])) and not n["is_local"]]


def at(w, place):
    """Every price that holds in this place."""
    p = w.place(place)
    return w.all("SELECT * FROM prices WHERE place=? ORDER BY rowid", place) + [r for r, n in _town_goods(w, p) if n["place"] == place or _their_own(w, n, p)]


def elsewhere(w, place):
    """What is sold in the same town, but not in this house of it."""
    here = {r["id"] for r in at(w, place)}
    return [r for r, _ in _town_goods(w, w.place(place)) if r["id"] not in here]


def usually(w, n):
    """Where somebody the player knows by name is to be found by day, in words, or ''. Only an ordinary day's work, and only a place the player knows."""
    if not n["known_name"] or n["doing"] == "dead":
        return ""
    plain = {**n, "variants": "[]"}  # not where they may have gone off to today
    spot = Counter(sim.scheduled(plain, h * 60)[0] for h in range(8, 18)).most_common(1)[0][0]
    p = w.place(spot) if spot else None
    if not p or not p["known"]:
        return ""
    return " By day they are usually here." if spot == w.here else f" By day they are usually at {p['name']}."


# ------------------------------------------------------------ helping oneself
def help_oneself(w, p, a, c):
    """Take priced goods with nobody to sell them: for the coin left in their place, or for nothing, which is theft like any other."""
    from .actions import into_hands, make_item
    n, count, seller = w.me["name"], max(1, int(a.quantity)), w.npc(p["seller"])
    due, left = p["copper"] * count, max(0, round(a.copper, 2))
    if p["kind"] == "service":
        c.fact(f"The {p['name']} is not a thing that can be taken.")
        return
    if not w.place(w.here)["indoor"]:
        c.fact(f"{sim.label(seller)}'s goods are not left lying about out here.")
        return
    if p["stock"] < count:
        c.fact(f"There {'is only ' + str(p['stock']) if p['stock'] else 'are none'} left.")
        return
    if w.me["coin"] < left:
        c.fact(f"You have only {rules.money(w.me['coin'])}.")
        return
    iid = make_item(w, p["name"], p["kind"], json.loads(p["tags"]), "place", w.here, "", p["material"], owner=seller["id"])
    w.x("UPDATE items SET qty=?,notes=? WHERE id=?", count, f"from the forge, by {seller['name']}" if p["kind"] == "part" else "", iid)
    it = w.one("SELECT * FROM items WHERE id=?", iid)
    heavy = carry.too_much(w, it, count)
    got = into_hands(w, it, count)
    if not got:
        w.x("DELETE FROM items WHERE id=?", iid)
        c.fact(f"You cannot carry the {p['name']} {'on top of all you have' if heavy else 'with your hands so full'}, and it stays where it is.")
        return
    c.became[a.target] = f"i{got}"
    w.x("UPDATE prices SET stock=stock-? WHERE id=?", count, p["id"])
    called = p["name"] + (f" (x{count})" if count > 1 else "")
    c.fact(f"You take the {called}. It is {sim.label(seller)}'s, and sells for {rules.money(due)}.")
    before = len(w.get("missing", []))
    if left < due:
        owners.took(w, it, got, a.quiet and not left, c)
        rows = w.get("missing", [])
        if len(rows) > before:
            rows[-1].update(due=due, left=0, name=called)
            w.set("missing", rows)
    if left:
        _put_down_coin(w, left)
        c.fact(f"You leave {rules.money(left)} for it{'' if left >= due else ', which is less than it costs'}. You have {rules.money(w.me['coin'])} left.")
        c.line(f"{n} takes a {called} of {seller['name']}'s, and leaves {rules.money(left)} for it.")
        if left >= due:
            w.x("UPDATE items SET owner='player' WHERE id=?", got)
            _settled(w, seller, called, w.here, left, None)
        else:
            _short(w, left)
    c.pass_time(1)


def leave_coin(w, copper, c):
    """Coin put down with nobody to hand it to: for what was last taken here and has not been missed yet. False if there is no such thing."""
    m = next((m for m in reversed(w.get("missing", [])) if m.get("due") and m["place"] == w.here and not m["noticed"]), None)
    if not m or copper <= 0:
        return False
    if w.me["coin"] < copper:
        c.fact(f"You have only {rules.money(w.me['coin'])}.")
        return True
    _put_down_coin(w, copper)
    seller, all_ = w.npc(m["owner"]), m["left"] + copper
    c.fact(f"You leave {rules.money(copper)} for the {m['name']}{'' if all_ >= m['due'] else ', which is less than it costs'}. You have {rules.money(w.me['coin'])} left.")
    c.line(f"{w.me['name']} leaves {rules.money(copper)} for {seller['name']}'s {m['name']}.")
    if all_ >= m["due"]:
        w.x("UPDATE items SET owner='player' WHERE id=?", m["item"])
        w.set("missing", [x for x in w.get("missing", []) if x != m])
        _settled(w, seller, m["name"], w.here, all_, m["fact"])
    else:
        _short(w, copper, m)
    c.pass_time(1)
    return True


def _put_down_coin(w, copper):
    me = w.me
    me["coin"] = round(me["coin"] - copper, 2)
    w.set("player", me)


def _short(w, copper, m=None):
    """Something has been left, and it is not enough: the thing is still missing, but less is owed for it."""
    rows = w.get("missing", [])
    i = rows.index(m) if m else len(rows) - 1
    if rows and rows[i].get("due"):
        rows[i]["left"] += copper
        w.set("missing", rows)


def _settled(w, seller, name, place, copper, fact):
    """Paid for in full, though nobody was there. Whoever is by has seen it; the seller has yet to find it."""
    said = f"{w.me['name']} took a {name} from {w.place(place)['name']} while {seller['name']} was out, and left the money for it."
    if fact:
        w.x("UPDATE facts SET text=? WHERE id=?", said, fact)
    else:
        eyes = [n["id"] for n in owners.watchers(w)]
        fact = social.add_fact(w, said, 0, eyes) if eyes else None
    w.set("coin_left", w.get("coin_left", []) + [dict(npc=seller["id"], name=name, place=place, copper=copper, minute=w.minute, fact=fact)])


def hour(w):
    """A seller comes back, and finds coin where goods had been. They know whose only if they have been told."""
    from . import agreements, promises
    promises.hour(w)
    agreements.hour(w)
    rows, wait = w.get("coin_left", []), []
    for x in rows:
        n = w.npc(x["npc"])
        if not n or n["doing"] == "dead":
            continue
        if asleep(n) or n["place"] != x["place"] and w.minute - x["minute"] <= 1440:
            wait.append(x)
            continue
        w.x("UPDATE npcs SET coin=coin+? WHERE id=?", x["copper"], n["id"])
        told = x["fact"] and w.val("SELECT 1 FROM fact_holders WHERE fact_id=? AND npc_id=?", x["fact"], n["id"])
        vectors.remember(w, n["id"], f"You came back to {w.place(x['place'])['name']} and found {rules.money(x['copper'])} lying there, and a {x['name']} gone: the full price of it. " + (f"You have heard it was {w.me['name']}." if told else "You do not know who it was."), "event")
        if told:
            social.shift(w, n["id"], "player", .25)
    if wait != rows:
        w.set("coin_left", wait)
