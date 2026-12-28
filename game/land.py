"""The water that stands on open ground after rain, and how many of each animal the land draws just now."""
import json
import re

from . import rules

FALL = (0, .5, 2, 5)         # what an hour of drizzle, rain and hard rain leaves
DAMP, SHALLOW, FLOOD = 8, 25, 70
WATERY = re.compile(r"\b(duck|goose|geese|swan|heron|crane|stork|egret|ibis|spoonbill|flamingo|stilt|avocet|wader|snipe|curlew|plover|sandpiper|redshank|godwit|teal|widgeon|coot|rail|moorhen|bittern|gull|tern|otter|frog)s?\b")
CHANCE = (.1, .45, .85, 1)   # that any are about on a given day: very sparse, sparse, some, common


def soak(wet, weather, temp):
    """One hour of weather on the ground: 0 bone dry, 100 flooded. It runs off slowly, and sun and wind take the rest. In frost nothing goes.
    Tried on years of the game's own weather: low ground is dry a little over half the time, mostly from spring to autumn, and under shallow water about a fifth, mostly in winter."""
    if weather["rain"]:
        wet = min(100, wet + FALL[weather["rain"]] * (.5 if temp < 1 else 1))
    if temp >= 0:
        wet = wet * .992 - (0 if weather["rain"] else .1 + .06 * temp + .03 * weather["wind"])
    return round(max(0, wet), 2)


def standing(w, p):
    """0 none, 1 puddles, 2 wide shallow water, 3 flooded. Low ground gathers it, high ground and rock shed it."""
    t = p["tags"]
    v = w.get("wet", 0) * (1.4 if {"low", "bog"} & set(t) else .4 if {"high", "rock"} & set(t) else .7 if "forest" in t else 1)
    return 0 if v < DAMP else 1 if v < SHALLOW else 2 if v < FLOOD else 3


def water_words(w, p):
    n, sky = standing(w, p), w.get("weather")
    if not n:
        return "none; the ground is wet from the rain" if sky["rain"] and rules.temperature(w, w.minute, sky) >= 1 else "none; the ground is damp" if sky["dry_hours"] < 24 else "none; the ground is dry"
    return ("puddles in the hollows", "wide and shallow, over all the lower ground", "deep in the hollows and over most of the ground")[n - 1] + (", skinned with ice" if rules.temperature(w, w.minute, sky) < -1 else "")


def wants(b):
    """What draws an animal to a piece of ground: water, cover or grazing."""
    tags = set(json.loads(b["tags"]))
    if WATERY.search(b["name"].lower()) or tags & {"water", "bog"} and not tags & {"forest", "open", "high"}:
        return "water"
    return "cover" if tags & {"forest", "dark"} and "open" not in tags else "grazing"


def numbers(w, p, b):
    """0 very sparse, 1 sparse, 2 some, 3 common."""
    month, wet = rules.date(w, w.minute)[0] + 1, standing(w, p)
    if wants(b) == "water":
        return 3 if wet >= 2 else 2 if {"water", "bog"} & set(p["tags"]) else wet
    if rules.temperature(w, w.minute, w.get("weather")) < -4:
        return 1
    if wants(b) == "cover":
        return 3 if month in (8, 9) else 2  # nuts and mast on the ground
    return 3 if 4 <= month <= 9 and wet else 2


def abroad(w, p, b):
    """Whether any are about here today. It holds all day, except that rain may bring them and drought take them."""
    return rules.rng(w, "abroad", p["id"], b["id"], rules.day(w.minute)).random() < CHANCE[numbers(w, p, b)]
