"""What anybody can see of the player's character just now: clothes, dirt, tiredness, scars. Nothing else about how they look is kept or told."""
import json

from . import craft, rules


def today(w):
    me, out = w.me, []
    for i in w.all("SELECT * FROM items WHERE holder_type='player' AND slot='worn' AND kind='clothing' AND qty>0 ORDER BY id"):
        q = craft.quality(w, i)
        state = "" if i["cond"] > 70 else "worn " if i["cond"] > 35 else "ragged "
        out.append(f"{state}{i['name']}" + ("" if q in (None, 2) else f" ({craft.TIERS[q]} work)"))
    grime, dust = me.get("grime", 20), me.get("dust", 0)
    out.append("freshly washed" if grime < 5 else "clean enough" if grime < 40 else "grubby from the day" if grime < 75 else "dirty, and smells of work")
    if dust >= 20:
        out.append("sawdust and shavings on them" if dust < 60 else "covered in sawdust")
    if me["fatigue"] >= 72:
        out.append("worn out" if me["fatigue"] >= 93 else "tired about the eyes")
    if w.get("scars"):
        out.append("scarred: " + ", ".join(w.get("scars")))
    return out


def seen(w, npc):
    """What a villager who is in front of them can see."""
    called = w.me["name"] if npc["knows_player"] else "the stranger"
    if not w.place(w.here)["indoor"] and rules.light(w, w.minute) == "dark":
        return [f"  It is too dark to see more of {called} than a shape."]
    return [f"  Clothes and state of {called} today: {', '.join(today(w))}."]


def wear_on(me, minutes, activity):
    """Dirt gathers on whoever works."""
    me["grime"] = min(100, me.get("grime", 20) + minutes * {"work": .12, "travel": .05}.get(activity, .01))
    if activity == "work":
        me["dust"] = min(100, me.get("dust", 0) + minutes * .25)


# ------------------------------------------------------------ saves from when the game had attraction in it
GONE = ("drawn", "drew", "asked", "bared", "offered", "forward", "affairs", "reckoned", "grown_facts", "warm", "pairs")
FACTS = ("% have been to bed together.", "% bared their chest or more to %", "% clothes open to % on purpose, at %", "% asked % to bed, at %", "% was seen going in with %, and it was a good while before they came out.")
MEMORIES = ("You went to bed with %", "You and % have been to bed together.", "There is something between you and % now, and you both know it.", "You and % stood talking longer than there was any need to.", "You have begun to look out for %.",
            "You saw it yourself: % was seen going in with %", "% clothes open to you on purpose.%", "% asked you to bed.%", "You found out about % and %.")


def old(w):
    return bool(w.me.get("look")) or bool(w.val(f"SELECT 1 FROM meta WHERE key IN ({','.join('?' * len(GONE))})", *GONE))


def leave_out(w):
    """Take all of that out of a save: the written look, who was drawn to whom, and the talk and memories of it. Everything else stays."""
    ids = {*w.get("grown_facts", []), *(r["id"] for t in FACTS for r in w.all("SELECT id FROM facts WHERE text LIKE ?", t))}
    for table, col in (("facts", "id"), ("fact_holders", "fact_id")):
        w.x(f"DELETE FROM {table} WHERE {col} IN (SELECT value FROM json_each(?))", json.dumps(sorted(ids)))
    for t in MEMORIES:
        w.x("DELETE FROM memories WHERE kind='event' AND text LIKE ?", t)
    w.x(f"DELETE FROM meta WHERE key IN ({','.join('?' * len(GONE))})", *GONE)
    me = w.me
    me.pop("look", None)
    w.set("player", me)
