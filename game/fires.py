"""Fires in stoves and hearths: lit with something that burns, giving light and heat close by for as long as it lasts, and then out.

A lit one has the tags LIT on it, so that whatever asks for fire or light within reach finds it. `fires` in meta: {item: the minute it burns out}. `bundles`: {item: how many are left in a basket or a bundle of fuel}."""
import json
import re

from . import rules
from .db import asleep

HEARTH = re.compile(r"\b(stove|hearth|fireplace|brazier|oven|fire ?pit|grate|range)s?\b")
LIT = ("burning", "fire", "light")
FUEL = [(re.compile(rf"\b({x})s?\b"), n) for x, n in (("coal|charcoal", 120), ("peat|turf|turves", 120), ("log|billet|firewood|cordwood", 90), ("dung cake|dung", 90), ("plank|board|stave|branch|branches", 50), ("stick|kindling|twig", 12), ("shaving|straw|reed|bark|paper", 5))]
WOOD = {"larch", "ash", "alder", "oak", "sycamore", "pear", "wood"}
MANY = re.compile(r"\b(basket|sack|bundle|armful|stack|pile|load|creel)s? of\b")
HOLD = 240  # minutes' worth that a stove will take at once


def is_hearth(it):
    return it["kind"] == "fixture" and bool(HEARTH.search(it["name"].lower()))


def lit(it):
    return "burning" in json.loads(it["tags"] or "[]")


def burns(it):
    """How many minutes one of a thing burns, or 0."""
    if it["kind"] not in ("material", "made", "part") or re.search(r"\b(wet|green)\b", it["name"].lower()):
        return 0
    return next((n for r, n in FUEL if r.search(it["name"].lower())), 90 if it["kind"] == "material" and WOOD & set(json.loads(it["tags"] or "[]")) else 0)


def _left(w, it):
    """How many there are of it: a basket of them is more than one."""
    return w.get("bundles", {}).get(str(it["id"]), 12) if MANY.search(it["name"].lower()) else it["qty"]


def _use(w, it, n):
    if not MANY.search(it["name"].lower()):
        w.x("UPDATE items SET qty=MAX(0,qty-?) WHERE id=?", n, it["id"])
        return
    left, b = _left(w, it) - n, {k: v for k, v in w.get("bundles", {}).items() if k != str(it["id"])}
    if left > 0:
        w.set("bundles", {**b, str(it["id"]): left})
        return
    w.set("bundles", b)
    kind = MANY.search(it["name"].lower())[1]
    if kind in ("basket", "sack", "creel"):
        w.x("UPDATE items SET name=?,kind='container',tags='[]',notes='' WHERE id=?", kind, it["id"])
    else:
        w.x("UPDATE items SET qty=0 WHERE id=?", it["id"])


def _set(w, it, on):
    tags = [t for t in json.loads(it["tags"] or "[]") if t not in LIT] + (list(LIT) if on else [])
    w.x("UPDATE items SET tags=? WHERE id=?", json.dumps(tags), it["id"])


def kindle(w, a, c):
    """Light a stove or a hearth, or put more on one that is lit."""
    from . import actions, manifest
    here = manifest.items_at(w, w.here)
    it = actions.item(w, a.target) or next((i for i in here if is_hearth(i)), None)
    if not it or not is_hearth(it):
        c.fact("There is no stove or hearth here to light.")
        return
    fuel = actions.item(w, a.weapon) or next((i for i in manifest.carried(w) + here if burns(i) and i["kind"] == "material" and i["owner"] in ("", "player")), None)
    if not fuel or not burns(fuel):
        c.fact(f"There is nothing here to burn in the {it['name']}." if not fuel else f"The {fuel['name']} is not something to burn.")
        return
    was = lit(it)
    if not was and not actions.reach_tags(w) & {"fire", "flame"}:
        c.fact("You have nothing to strike a light with.")
        return
    until = max(w.minute, w.get("fires", {}).get(str(it["id"]), 0)) if was else w.minute
    room = (w.minute + HOLD - until) // burns(fuel)
    n = int(min(max(1, a.quantity), _left(w, fuel), max(room, 0 if was else 1)))
    if n < 1:
        c.fact(f"The {it['name']} will take no more for now.")
        return
    _use(w, fuel, n)
    c.pass_time(3 if was else 8)
    w.set("fires", {**w.get("fires", {}), str(it["id"]): max(until, w.minute) + n * burns(fuel)})
    _set(w, it, True)
    what = re.sub(r"^.*\bof\s+", "", fuel["name"]) if MANY.search(fuel["name"].lower()) else fuel["name"]
    c.fact(f"You {'put more on' if was else 'light'} the {it['name']}, with {n} of the {what}. It gives light enough to work by, close to it, and should last about {rules_hours(w.get('fires')[str(it['id'])] - w.minute)}.")


def rules_hours(n):
    return f"{round(n / 10) * 10} minutes" if n < 55 else "an hour" if n < 75 else f"{round(n / 30) / 2:g} hours"


def burn(w, seen, awake):
    """By the clock, whether or not anybody is there."""
    fires = w.get("fires", {})
    out = [k for k, t in fires.items() if t <= w.minute]
    for k in out:
        it = w.one("SELECT * FROM items WHERE id=?", int(k))
        if it:
            _set(w, it, False)
            if awake and it["holder_type"] == "place" and it["holder_id"] == w.here:
                seen.add(f"The fire in the {it['name']} burns out.")
    if out:
        w.set("fires", {k: t for k, t in fires.items() if k not in out})


def light(w):
    """How many minutes there will be light to work by here: None for as long as anybody likes, 0 for none."""
    from . import manifest
    if rules.light(w, w.minute) != "dark":
        return None
    near = manifest.carried(w) + manifest.items_at(w, w.here)
    if any("light" in json.loads(i["tags"] or "[]") and not lit(i) for i in near):
        return None
    if any(is_hearth(i) and i["owner"] not in ("", "player") for i in near) and any(not asleep(n) for n in w.present()):
        return None  # those whose fire it is keep it in while they are up
    return max([w.get("fires", {}).get(str(i["id"]), 0) - w.minute for i in near if lit(i)], default=0)


# ------------------------------------------------------------ giving a piece of work up
def drop(w, j, c):
    """What was taken for it comes back if nothing has been done to it yet."""
    from . import actions
    if j["place"] != w.here:
        c.fact(f"The {j['name']} is at {w.place(j['place'])['name']}.")
        return
    used, worked = w.get("stock_of", {}).get(str(j["id"]), []), j["done"] > 0 or (w.get("pieces", {}).get(str(j["id"])) or {}).get("hours", 0) > 0
    w.x("UPDATE projects SET status='left' WHERE id=?", j["id"])
    w.set("stock_of", {k: v for k, v in w.get("stock_of", {}).items() if k != str(j["id"])})
    back = []
    for i, n in ([] if worked else used):
        it = w.one("SELECT * FROM items WHERE id=?", i)
        if not it:
            continue
        if it["qty"] > 0:
            w.x("UPDATE items SET qty=qty+? WHERE id=?", n, i)
        else:
            w.x("UPDATE items SET qty=?,holder_type='place',holder_id=?,slot='',inside=0 WHERE id=?", n, w.here, i)
            actions.into_hands(w, w.one("SELECT * FROM items WHERE id=?", i))
        back.append(it["name"])
    c.fact(f"You give up the {j['name']}." + (f" Nothing had been done to it yet, so you have the {' and the '.join(back)} again as before." if back else " What was cut for it is of no use now." if worked else ""))
    c.pass_time(1)
