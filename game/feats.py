"""Things pulled off for the first time. Each is worth a large amount of practice in its skill, once in a life, on top of whatever the try itself taught.

The list is packed (feats.bin), because finding out what is on it is part of the game: DO NOT unpack it if you are playing. Nothing here or in any prompt says
what is on it, and only those already earned are ever shown. What is below is the engine alone: what the rules can see happen, and how it is compared.

Everything comes from what the rules settled: dice, distances, wounds, hours, weather. An attempt whose difficulty was put on it by a model is never looked at,
so nothing can be talked into being a feat."""
import json
import zlib
from functools import lru_cache
from pathlib import Path

from . import carry, craft, crafts, harm, rules

HOURS = (10, 20, 40, 75, 120)  # practice, from what a beginner might manage to what few ever do
LIGHT = {"dark": 0, "half light": 1, "daylight": 2}
# how things stood, known of every happening
ALWAYS = ("level", "hour", "month", "light", "rain", "wind", "temp", "indoor", "burden", "fatigue", "hunger", "hurt", "alone")
ROLLED = ("margin", "dice", "dc")
# what else is known of each kind of happening, and which skills it can count for
KINDS = dict(
    found=(("fieldcraft", "notice"), ROLLED + ("size", "wary", "fierce", "paces", "new", "numbers")),
    neared=(("fieldcraft", "footing"), ROLLED + ("size", "wary", "fierce", "paces", "first", "alert")),
    caught=(("fieldcraft",), ROLLED + ("size", "wary", "fierce", "paces", "alert", "tool", "animal")),
    tracked=(("fieldcraft",), ROLLED + ("size", "depth", "hours")),
    dressed=(("fieldcraft",), ROLLED + ("size",)),
    gathered=(("fieldcraft", "healing"), ROLLED + ("count", "new")),
    shot=(("shooting",), ROLLED + ("size", "wary", "fierce", "paces", "alert", "depth", "killed")),
    struck=(("fighting",), ROLLED + ("size", "wary", "fierce", "alert", "charging", "bare", "depth", "killed")),
    defended=(("fighting",), ROLLED + ("foe_skill", "foe_armed", "bare")),
    evaded=(("fighting", "footing"), ("missed_by", "foe_skill", "foe_armed", "bare")),
    got_away=(("footing",), ROLLED + ("foe_skill", "foe_armed")),
    unseen=(("footing",), ROLLED + ("watchers", "owner_there")),
    walked=(("footing", "labour"), ("minutes", "new")),
    hired=(("labour",), ("hours", "went")),
    shopwork=(("woodwork", "labour"), ROLLED + ("hours",)),
    noticed=(("notice", "timber", "labour", "footing", "fieldcraft", "woodwork"), ("dc", "skill")),
    way_found=(("notice", "fieldcraft", "footing"), ("dc",)),
    chose=(("timber",), ROLLED + ("careful",)),
    finished=((*crafts.ALL, "timber"), ROLLED + ("tier", "hours", "parts", "known", "right", "choice", "stuff", "crafts")),
    altered=(crafts.ALL, ROLLED + ("tier", "mend", "worn", "hours")),
    fitted=((*crafts.ALL, "timber"), ROLLED + ("tier", "whole", "parts", "known")),
    cooked=(("cooking",), ROLLED + ("tier", "meals", "whole")),
    tended=(("healing",), ROLLED + ("depth", "gone_bad", "own", "dressing")),
)
TESTS = {"<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b, "==": lambda a, b: a == b}


@lru_cache(maxsize=1)
def _list():
    return json.loads(zlib.decompress((Path(__file__).parent / "feats.bin").read_bytes()))


def stands(w):
    me, sky = w.me, w.get("weather")
    return dict(hour=rules.tod(w.minute) // 60, month=rules.date(w, w.minute)[0] + 1, light=LIGHT[rules.light(w, w.minute)], rain=sky["rain"], wind=sky["wind"],
                temp=rules.temperature(w, w.minute, sky), indoor=int(bool(w.place(w.here)["indoor"])), burden=carry.burden(w), fatigue=me["fatigue"], hunger=me["hunger"],
                hurt=harm.penalty(w, "player"), alone=int(not w.present()))


def meets(feat, kind, facts):
    return feat["kind"] == kind and all(facts.get(k) is not None and TESTS[t](facts[k], v) for k, t, v in feat["when"])


def saw(w, c, kind, r=None, made_by="", **facts):
    """Something has just happened. If it is on the list and has not been done in this life, it is a feat."""
    if not c:
        return
    if kind == "hired":
        from . import agreements
        agreements.hired(w, c)
    done, rolled = w.get("feats") or [], dict(margin=r["margin"], dice=sum(r["dice"]), dc=r["dc"]) if r else {}
    facts, had = {**stands(w), **rolled, **{k: int(v) if isinstance(v, bool) else v for k, v in facts.items()}}, {x["id"] for x in done}
    best = {}
    for f in _list():
        if made_by and f["skill"] != made_by and not (f["skill"] == "timber" and made_by == "woodwork"):  # it belongs to the craft that did it
            continue
        if f["id"] in had or not meets(f, kind, {**facts, "level": w.me["skills"].get(f["skill"], 0)}):
            continue
        if f["rank"] > best.get(f["skill"], f)["rank"] or f["skill"] not in best:
            best[f["skill"]] = f
    for f in best.values():  # one thing done is one feat of a skill, the hardest it was. The others are there for another day
        hours = HOURS[f["rank"] - 1]
        done = done + [dict(id=f["id"], name=f["name"], skill=f["skill"], hours=hours, minute=w.minute)]
        w.set("feats", done)
        dice = f" The dice: {r['dice'][0]}+{r['dice'][1]}{r['bonus']:+d} against {r['dc']}." if r else ""
        c.rolls.append(f"A feat: {f['name']}.{dice} It is worth {hours} hours of practice at {f['skill']}.")
        craft.practise(w, f["skill"], hours, c)


def earned(w):
    """For the journal: only what has been done, never how many there are."""
    return [dict(title=x["name"][:1].upper() + x["name"][1:], sub=f"{x['skill']}, {x['hours']} hours of practice", body=f"{rules.stamp(w, x['minute'])}.", notes=[]) for x in w.get("feats") or []]
