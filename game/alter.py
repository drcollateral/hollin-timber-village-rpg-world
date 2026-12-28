"""Changing a thing that is already there. It is the same thing before, during and after: one goes in and one comes out, still where it was, still whoever's it was,
with its history. Nothing here ever makes a second one. Making something new uses its materials up instead, and is work (actions._start)."""
import json
import re

from . import craft, crafts, feats, gear, manifest, parts, rules

CLOTH = {"wool", "linen", "canvas", "hemp", "cloth"}
NEVER = {"food", "drink", "remedy", "carcass", "animal", "coin"}
FEATURE = {"neck", "neckline", "sleeve", "hem", "collar", "cuff", "waist", "handle", "grip", "edge", "rim", "lid", "side", "leg", "back", "pattern", "carving", "leaf", "leave", "flower", "letter", "initial", "name"}
MEND = re.compile(r"\b(mend|repair|patch|darn|fix)(ed|ing|s|es)?\b")


def _noun(name):
    """The word that says what a thing is."""
    ws = re.findall(r"[a-z]+", re.split(r" of | with |,|\(", name.lower())[0])
    return ws[-1] if ws else ""


def called(it, detail):
    """What the thing is called afterwards, without a word for how well it is made. It is still that kind of thing."""
    bare, noun = plain(it["name"]), _noun(plain(it["name"]))
    new = re.sub(r"^(a|an|the|my|this|that)\s+", "", " ".join(re.sub(r"[^a-z' -]", " ", detail.lower()).split()))
    new = " ".join(x for x in new.split() if x not in craft.TIERS)[:60].strip(" -'")
    if not new or MEND.search(new) and set(craft._w(MEND.sub(" ", new))) <= set(craft._w(bare)):
        return bare
    if parts.one(_noun(new)) == parts.one(noun) and re.search(r" with ", new):  # 'shirt with a low neck' is a 'low neck shirt', so that what it is stays the last word
        head, rest = new.split(" with ", 1)
        new = f"{re.sub(r'^(a|an|the) ', '', rest)} {head}"
    elif parts.one(last := (re.findall(r"[a-z]+", new) or [""])[-1]) != parts.one(noun) and (parts.one(last) in FEATURE or gear.form_of(bare) or parts.split(bare) or parts.one(noun) in craft.PARTS):
        # boots may become shoes, but a neck is not a shirt, and a thing with parts goes on being what it is
        new = f"{re.sub(rf' ?{noun}s?( |$)', ' ', new).strip()} {noun}"
    return new


def plain(name):
    return next((name[len(t) + 1:] for t in craft.TIERS if name.startswith(t + " ")), name)


def of_it(it):
    """What a thing is itself made of, so that it is not asked for again."""
    ws = set(json.loads(it["tags"] or "[]")) | set(gear.words(f"{it['name']} {it['material'] or ''}"))
    if not it["material"] and craft.stuff_of([it]) == "cloth" and not ws & CLOTH:  # cloth of a kind nobody wrote down may be any of them
        ws |= CLOTH
    return ws


def stuff(it):
    """The one word for what it is made of. Never its own name: thread out of a shirt is not made of 'low v-necked shirt'."""
    ws = gear.words(it["material"] or "") or json.loads(it["tags"] or "[]") or [x for x in gear.words(it["name"]) if x in CLOTH | {"leather", "hide"} | set(gear.WOODS)]
    return ws[0] if ws else {"cloth": "wool", "leather": "leather"}.get(craft.stuff_of([it])) or _noun(plain(it["name"])) or "wood"


def plan(w, it):
    """What was begun on it and not finished."""
    return w.get("altering", {}).get(str(it["id"]))


def _set(w, iid, p):
    d = w.get("altering", {})
    d.pop(str(iid), None)
    w.set("altering", {**d, str(iid): p} if p else d)


def _refuse(w, it):
    if it["kind"] in NEVER:
        return f"The {it['name']} is not a thing you alter."
    if it["name"].startswith("broken "):
        return f"The {it['name']} is past altering. What is still sound in it could be saved by taking it apart."
    if it["holder_type"] == "place" and it["owner"] not in ("", "player") and not (it["owner"] == "odrun" and it["kind"] != "fixture" and w.get("shop_hand", True)):
        return f"The {it['name']} is not yours to alter."
    return ""


def alter(w, it, a, c):
    """The player changes one thing they have (or some of a stack)."""
    from .actions import gather, item, move_item, reach_tags
    no = _refuse(w, it)
    if no:
        c.fact(no)
        return
    p, name = plan(w, it), called(it, a.detail)
    going = p and (not a.detail.strip() or name == p["to"] or set(craft._w(name)) & set(craft._w(p["to"])) - set(craft._w(plain(it["name"]))))
    n = max(1, min(int(a.quantity or 1), int(it["qty"])))
    if not going:
        mend = name == plain(it["name"])
        if mend and it["cond"] >= 100:
            c.fact(f"There is nothing about the {it['name']} that wants mending. If it is to be changed, it is not clear how.")
            return
        p = dict(to=name, mend=mend, hours=max(.1, min(60, a.hours or 1)) * n, done=0, dc=rules.DIFFICULTY[a.difficulty], tools=[t for t in a.tools if t])
    lack = [t for t in p["tools"] if t not in reach_tags(w)]
    if lack:
        c.fact(f"You cannot alter the {it['name']} here: nothing to {', '.join(lack)} with.")
        return
    if rules.light(w, w.minute) == "dark" and "light" not in reach_tags(w):
        c.fact("It is too dark to work without a light.")
        return
    if not going:
        used, _ = gather(w, {m: n for m in a.materials if m and m not in of_it(it)}, name, c, but=it["id"])  # only what is put on or let in; the thing itself is not used up
        if used is None:
            return
        if used:
            c.fact("You use " + ", ".join(f"{u:g} {i['name']}" for i, u in used) + ".")
    if n < it["qty"]:  # the rest of the stack stays as it is
        was = it["id"]
        it = item(w, f"i{move_item(w, it, it['holder_type'], it['holder_id'], it['slot'], n, it['inside'])}")
        c.became[f"i{was}"] = f"i{it['id']}"
    _set(w, it["id"], p)

    before = craft.before(w)
    good = [k for k in ("edges", "light", "clear") if before[k]] + (["care"] if a.careful else []) + (["practised"] if w.get("made", {}).get(p["to"], 0) >= craft.PRACTISED else [])
    pace, start = 1.25 if a.careful else 1, c.minutes
    left = max(5, round((p["hours"] - p["done"]) * 60 * pace))
    c.pass_time(min(left, 600, max(5, a.minutes) if a.minutes else 600), "work")
    spent = c.minutes - start
    craft.dull(w, spent / 60 if p["tools"] and crafts.of_item(it) in crafts.CUTS else 0)
    if spent < left:
        p["done"] = round(p["done"] + spent / 60 / pace, 2)
        _set(w, it["id"], p)
        c.fact(f"You are {p['done']:g} hours into altering the {it['name']}, of about {p['hours']:g}. It is not done yet, and it is still the same {_noun(plain(it['name']))}.")
        return
    _set(w, it["id"], None)

    skill = p.get("skill") or crafts.of_item(it)
    what = f"Mending the {it['name']}" if p["mend"] else f"Altering the {it['name']}"
    r = c.roll("alter", skill, p["dc"], what, len(good), False)
    natural, old = sum(r["dice"]), craft.quality(w, it)
    old = 2 if old is None else old
    t = craft.tier(w.me["skills"][skill], natural, r["margin"], len(good) == 5)
    c.rolls[-1] += f": {craft.TIERS[t]}" + (f" (in your favour: {', '.join(craft.RIGHT[k] for k in good)})" if good else "")
    craft.bench_hours(w, spent / 60, p["dc"], c, r, skill)
    if r["margin"] <= -8 or natural == 2:
        new, name, cond = max(0, min(old - 1, 1)), plain(it["name"]), max(1, it["cond"] - 25)
    else:
        new, name = min(old, craft.whole([old, t])), p["to"]  # good work keeps what was there; it does not make the rest of the thing better than it was
        cond = min(100, it["cond"] + 25 + 5 * max(0, r["margin"])) if p["mend"] else it["cond"]
        w.set("made", {**w.get("made", {}), p["to"]: w.get("made", {}).get(p["to"], 0) + 1})
    label = _become(w, it, name, old, new, cond)
    if name == p["to"]:
        feats.saw(w, c, "altered", r, tier=t, mend=bool(p["mend"]), worn=it["cond"], hours=p["hours"], made_by=skill)
    if name != p["to"]:
        c.fact(f"It goes wrong. The {it['name']} is spoiled by it: it is {craft.TIERS[new]} work now, and nothing like what you meant.")
        c.line(f"{w.me['name']} spoils the {it['name']}, trying to alter it.")
    else:
        c.fact((f"You mend the {it['name']}. It is {'as sound as ever' if cond >= 100 else 'sounder than it was'}." if p["mend"] else f"The {it['name']} is now a {label}: the same one, altered. There is no other.")
               + (f" It is {craft.TIERS[new]} work now, where it was {craft.TIERS[old]}." if new < old else f" It is still {craft.TIERS[new]} work."))
        c.line(f"{w.me['name']} {'mends' if p['mend'] else 'alters'} the {it['name']}.")


def _become(w, it, name, old, new, cond):
    """The thing takes its new name and state. It keeps its id, and with it its place, its owner, its maker, what is in it and all that is remembered of it."""
    key = str(it["id"])
    m = w.get("worth", {}).get(key, {})
    if gear.form_of(it["name"]):  # how it handles, as it is, before the change
        g = json.loads(json.dumps(gear.of(w, it)))
        less = gear.TIER_LEVEL[new] - gear.TIER_LEVEL[old]
        g["a"] = {k: v + less for k, v in (g["a"] or ({k: 0 for k in gear.FORMS[g["form"]]["names"]} if less else {})).items()}
        gear.put(w, it["id"], g)
    pieces = dict(m.get("parts") or craft.parts_of(w, it))
    made_of = dict(m.get("made_of") or {})
    if new < old:
        for p in pieces:  # taking it apart does not undo the harm
            pieces[p] = min(pieces[p], new + 2)
        main = next(iter(pieces), None)
        if main:
            pieces[main] = min(pieces[main], new)
        for p, d in made_of.items():
            if p in pieces:
                d = made_of[p] = {**d, "name": craft.named(pieces[p], plain(d["name"]))}
                if p == main and d.get("gear"):
                    d["gear"] = {**d["gear"], "a": dict(gear.of(w, it)["a"])}
    parts.record(w, it["id"], tier=new, kind=name, parts=pieces, maker=parts.maker_of(w, it), **({} if m or plain(it["name"]) != it["name"] else {"unsaid": True}), **({"made_of": made_of} if made_of else {}))
    notes = (it["notes"] or "").replace(f"{craft.TIERS[old]} work", f"{craft.TIERS[new]} work", 1)
    by = f"altered by {w.me['name']}"
    label = craft.named(new, name) if plain(it["name"]) != it["name"] or m and not m.get("unsaid") else name  # a thing whose name never said how good it is still does not
    w.x("UPDATE items SET name=?,cond=?,notes=? WHERE id=?", label, cond, notes if by in notes or name == plain(it["name"]) else f"{by}; {notes}".rstrip("; "), it["id"])
    return label


def known_by(w, word):
    """Something of that kind the player has within reach, to be told about when they set out to make another from nothing."""
    return next((i for i in manifest.carried(w) + manifest.items_at(w, w.here) if i["kind"] not in NEVER | {"material"} and parts.one(_noun(i["name"])) == parts.one(word)), None)
