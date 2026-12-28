"""Where goods can be had. A thing is sold at the place it is priced at; and if that is a town, also in whichever house of the town is its seller's own."""
import json
import re
from collections import Counter

from . import sim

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
