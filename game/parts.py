"""Parts are things. A blade, a guard or a haft can be made, bought, ordered, found, stolen, sold and kept, and it stays as good as whoever made it left it.

Fitting parts together is work of its own, with a roll of its own. If it goes badly the thing can be taken apart and fitted again, and costs only the time."""
import json
import random
import re

from . import callings, carry, craft, crafts, feats, gear, manifest, rules

METAL = {"blade", "blades", "head", "guard", "pommel", "iron"}   # smith's work, unless the thing itself is a wooden one
WOODEN = {"mallet", "broom", "ladder", "stool", "box", "yoke", "bow"}
HANDLES = {"haft", "shaft", "handle", "handles", "grip"}         # one word for another, near enough
ALONE = {"blade", "guard", "pommel", "haft", "shaft", "handle", "grip", "stave"}  # clear enough without the name of the thing they are for
OLD = {"old", "rusty", "worn", "broken", "spare", "loose", "forged", "steel", "iron"}
METALS = re.compile(r"\b(iron|steel|bronze|brass|copper|silver)\b")
TAGS = dict(sword=["cut"], knife=["cut", "carve"], dagger=["cut"], axe=["cut", "split"], hatchet=["cut", "split"], spear=["spear"], drawknife=["shape"], chisel=["chisel"], chisels=["chisel"], gouge=["gouge"], saw=["saw"], plane=["plane"], bow=["bow"])
STOCK = (("axe head", 70), ("knife blade", 60), ("spear head", 55))  # what a smith has loose on the shelf, and the plain price
KNOWN = dict(woodworker=("axe", "hatchet", "mallet", "broom", "chisel", "gouge", "stool"), hunter=("spear", "axe"), labourer=("axe", "broom"))


def one(x):
    return x if x in craft.PARTS else x[:-1] if x.endswith("s") else x


def split(name):
    """(the thing it is a part of, or '', and which part), or None for what is not a part."""
    name = re.sub(r"\b(spear|axe|sword|knife|dagger|hatchet|mallet)(head|blade|shaft|haft|handle)\b", r"\1 \2", name.lower())
    words = [x for x in re.findall(r"[a-z]+", re.split(r" of | for |,|\(", name)[0]) if x not in craft.TIERS]
    if not words:
        return None
    last = words[-1]
    thing = next((one(x) for x in reversed(words[:-1]) if one(x) in craft.PARTS), "")
    if thing:
        for p in craft.PARTS[thing]:
            if one(p) == one(last) or p in HANDLES and last in HANDLES:
                return thing, p
        return None
    return ("", last) if last in ALONE and last not in craft.PARTS else None


def goes(it, thing):
    """Which place in the thing this item would fill, or ''."""
    s = split(it["name"]) if it["kind"] in ("part", "material", "made", "tool") and it["cond"] > 0 else None
    if not s or s[0] not in ("", thing):
        return ""
    return next((p for p in craft.PARTS[thing] if p == s[1] or p in HANDLES and s[1] in HANDLES), "")


def metal(name):
    """Whether making this is a smith's work."""
    s = split(name)
    if s:
        return s[1] in METAL and s[0] not in WOODEN
    last = one((craft._w(name) or [""])[-1])
    return last in craft.PARTS and last not in WOODEN and last != "plane" and bool(METAL & set(craft.PARTS[last]))


def thing_in(text):
    """The thing of parts that some words name last, or ''."""
    return next((one(x) for x in reversed(re.findall(r"[a-z]+", text.lower())) if one(x) in craft.PARTS), "")


def reach(w):
    """What the player could fit together: what they carry, and what lies here that is theirs or nobody's."""
    mine = ("", "player", "odrun") if w.get("shop_hand", True) else ("", "player")
    return [i for i in w.all("SELECT * FROM items WHERE qty>0 AND kind<>'fixture' AND (holder_type='player' OR holder_type='place' AND holder_id=? AND hidden=0) ORDER BY id", w.here)
            if (i["holder_type"] == "player" or i["owner"] in mine) and i["inside"] not in carry.shut(w)]


def begun(w):
    """The things the player has at least one part of within reach, and those they have every part of."""
    have = reach(w)
    some, all_ = [], []
    for t, names in craft.PARTS.items():
        got = {goes(i, t) for i in have} - {""}
        if got and any((split(i["name"]) or ("",))[0] == t for i in have):
            some.append(t)
            if got == set(names):
                all_.append(t)
    return some, all_


def maker_of(w, it):
    m = w.get("worth", {}).get(str(it["id"]), {})
    return m.get("maker") or (it["notes"].rsplit(", by ", 1)[1].rstrip(".") if ", by " in (it["notes"] or "") else "")


def record(w, iid, **k):
    all_ = w.get("worth", {})
    all_[str(iid)] = {**all_.get(str(iid), {}), **k}
    w.set("worth", all_)


def turn_out(w, name, t, parts, by, holder, owner, plain, slot="pack", material=""):
    """Put a newly made part or thing into the world. (id)"""
    s, form = split(name), gear.form_of(name)
    ws = set(gear.words(name))
    thing = one((craft._w(name) or [""])[-1])
    tags = [] if s and s[1] != "head" else ["head", name.replace(" ", "")] if s or ws & {"head", "tip", "point"} else TAGS.get(thing) or \
        (["cut", "carve"] if form == "knife" else ["cut", "split"] if form == "axe" else ["longbore"] if ws & {"auger", "borer"} else ["bore"] if "bit" in ws else [])
    material = material or ("steel" if metal(name) else "")
    iid = w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes) VALUES(?,?,?,?,?,?,?,?,?)", craft.named(t, name), "part" if s else "tool", json.dumps(tags), *holder, slot, owner, material,
              f"{craft.TIERS[t]} work, by {by}" if by else "").lastrowid
    record(w, iid, tier=t, kind=name, plain=plain, parts=parts, maker=by)
    gear.forge(w, iid, name, t, "", metal_made=metal(name), parts=parts)
    return iid


# ------------------------------------------------------------ fitting
def choose(w, thing, ids=()):
    """One item for every place in the thing, those named first. (what was chosen, what is wrong)"""
    have = reach(w)
    have.sort(key=lambda i: (f"i{i['id']}" not in ids, i["holder_type"] != "player"))
    out = {}
    for p in craft.PARTS[thing]:
        fit = [i for i in have if goes(i, thing) == p]
        named = [i for i in fit if f"i{i['id']}" in ids]
        if not named and len({i["name"] for i in fit}) > 1:
            return {}, f"There is more than one {p} here that would do. Say which."
        if fit:
            out[p] = fit[0]
    lack = [p for p in craft.PARTS[thing] if p not in out]
    return (out, "") if not lack else ({}, f"For a {thing} you still want {' and '.join(lack)}.")


def join(w, thing, chosen, t, by, label=""):
    """The parts become one thing. Each keeps its own quality and the name of whoever made it."""
    names = {p: chosen[p] for p in craft.PARTS[thing]}
    tiers = {p: 2 if craft.quality(w, i) is None else craft.quality(w, i) for p, i in names.items()}
    tiers["fitting"] = t
    whole = craft.whole(list(tiers.values()))
    words = craft._w(label)
    out = " ".join(label.lower().split()).removeprefix("a ").removeprefix("an ") if words and one(words[-1]) == thing else thing
    main = names[craft.PARTS[thing][0]]
    wood = next((i["material"] for p, i in names.items() if p not in METAL and i["material"]), "") or next((x for i in names.values() for x in gear.WOODS if x in f"{i['name']} {i['material']}"), "")
    worth, made_of = w.get("worth", {}), {}
    for p, i in names.items():
        made_of[p] = dict(name=i["name"], material=i["material"], by=maker_of(w, i), gear=w.get("gear", {}).get(str(i["id"])), tags=i["tags"], plain=worth.get(str(i["id"]), {}).get("plain", 30), owner=i["owner"])
        w.x("UPDATE items SET qty=qty-1 WHERE id=?", i["id"])
    who = "; ".join(f"{p} by {d['by']}" for p, d in made_of.items() if d["by"])
    owner = "odrun" if any(i["owner"] == "odrun" for i in names.values()) and w.get("shop_hand", True) else "player"
    iid = w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes) VALUES(?,'made',?,'place',?,'',?,?,?)", craft.named(whole, out), json.dumps(TAGS.get(thing, [])), w.here, owner, wood,
              f"{craft.TIERS[whole]} work, fitted by {by}" + (f": {who}" if who else "")).lastrowid
    record(w, iid, tier=whole, kind=out, plain=20 + sum(d["plain"] for d in made_of.values()), parts=tiers, maker=by, made_of=made_of)
    is_metal = bool(METALS.search(f"{main['material']} {main['name']}".lower())) or craft.PARTS[thing][0] in METAL and not main["material"]
    head = made_of[craft.PARTS[thing][0]]["gear"]
    gear.forge(w, iid, out, whole, wood, head if head and head["a"] and is_metal else None, metal_made=is_metal, parts=tiers)
    from . import owners
    for i in names.values():
        owners.became(w, i["id"], iid)
    return iid


def recipe(w, thing):
    return w.one("SELECT * FROM recipes WHERE id=?", f"fit-{thing}")


def fit(w, thing, ids, label, careful, c):
    """The player fits a thing together."""
    from .actions import into_hands
    chosen, wrong = choose(w, thing, ids)
    if wrong:
        c.fact(wrong)
        return
    if rules.light(w, w.minute) == "dark" and not any("light" in json.loads(i["tags"] or "[]") for i in manifest.carried(w) + manifest.items_at(w, w.here)):
        c.fact("It is too dark to fit anything without a light.")
        return
    rec = recipe(w, thing)
    guide = None if rec["known"] else craft.teacher(w, rec)
    was = craft.before(w)
    good = [k for k in ("edges", "light", "clear") if was[k]] + (["care"] if careful else []) + (["practised"] if w.get("made", {}).get(rec["output"], 0) >= craft.PRACTISED else [])
    if guide:
        w.x("UPDATE npcs SET held_until=? WHERE id=?", w.minute + 120, guide["id"])
        c.addressed.append(guide["id"])
    if not rec["known"] and not guide:
        c.fact("You have never been shown how this is fitted, and are guessing.")
    start, want = c.minutes, int(rec["hours"] * 60 * (1.25 if careful else 1))
    c.pass_time(want, "work")
    spent = (c.minutes - start) / 60
    if c.seen.cut and c.minutes - start < want:
        c.fact("You do not get the fitting done.")
        return
    held = next((i for p, i in chosen.items() if p not in METAL), None)  # a blade is fitted by working what it is fitted to
    skill = crafts.of_item(held) if held else "metalwork"
    level = w.me["skills"][skill]
    r = c.roll("fitting", skill, rec["dc"] if rec["known"] or guide else rec["dc_unknown"], f"Fitting the {thing} together", len(good), False)
    natural = sum(r["dice"])
    t = craft.tier(level, natural, r["margin"], len(good) == 5)
    if not rec["known"]:
        t = min(t, 3 if guide or natural == 20 else 2)
    c.rolls[-1] += f": {craft.TIERS[t]}" + (f" (in your favour: {', '.join(craft.RIGHT[k] for k in good)})" if good else "")
    craft.dull(w, spent / 2)
    iid = join(w, thing, chosen, t, w.me["name"], label)
    it = w.one("SELECT * FROM items WHERE id=?", iid)
    w.set("made", {**w.get("made", {}), rec["output"]: w.get("made", {}).get(rec["output"], 0) + 1})
    into_hands(w, it, 1)
    whole = craft.quality(w, it)
    c.rolls.append(f"The {it['name']} as a whole: {craft.TIERS[whole]}")
    c.fact(f"You fit the {thing} together. The fitting is {craft.TIERS[t]} work, and the whole of it {craft.TIERS[whole]}. If it does not suit you, it can be taken apart and fitted again.")
    c.line(f"{w.me['name']} fits a {thing} together. Anyone can see it is {craft.TIERS[whole]} work.")
    craft.bench_hours(w, spent, rec["dc"], c, r, skill)
    feats.saw(w, c, "fitted", r, tier=t, whole=whole, parts=len(chosen), known=bool(rec["known"]), made_by=skill)
    craft.study(w, rec, spent * (1.5 if guide else .5), c)
    craft.renown(w, it["name"], whole)


def fitted_by(w, npc, thing, c):
    """A villager fits the player's parts together. (name of the thing, or False)"""
    from .actions import into_hands
    chosen, wrong = choose(w, thing)
    level = craft.hand(w, npc)
    if wrong or level is None:
        return False
    hours = recipe(w, thing)["hours"]
    w.x("UPDATE npcs SET held_until=? WHERE id=?", w.minute + int(hours * 60) + 10, npc["id"])
    r = rules.rng(w, "fitted for them", npc["id"], w.minute)
    natural, good = r.randint(1, 10) + r.randint(1, 10), r.randint(2, 5)
    t = craft.tier(level, natural, natural + level + good - 11, good == 5)
    iid = join(w, thing, chosen, t, npc["name"] if npc["known_name"] else npc["epithet"])
    if c:
        c.pass_time(int(hours * 60))
    it = w.one("SELECT * FROM items WHERE id=?", iid)
    into_hands(w, it, 1)
    return it["name"]


# ------------------------------------------------------------ taking apart
def apart(w, it, c):
    from .actions import into_hands
    broken = it["name"].startswith("broken ")
    thing = thing_in(it["name"])
    if not thing or split(it["name"]) or it["kind"] == "fixture" or one((craft._w(re.split(r" of |,|\(", it["name"])[0]) or [""])[-1]) != thing:
        c.fact(f"The {it['name']} is not a thing of parts that would come apart whole.")
        return
    if it["owner"] not in ("", "player") and not (it["owner"] == "odrun" and w.get("shop_hand", True)):
        c.fact("It is not yours to take apart." if it["holder_type"] == "place" else "It was never yours, but you take it apart.")
        if it["holder_type"] == "place":
            return
    if carry.within(w, it["id"]):
        c.fact("There are things in it.")
        return
    m = w.get("worth", {}).get(str(it["id"]), {})
    tiers = m.get("parts") if len(m.get("parts") or {}) > 1 else craft.parts_of(w, it) or {p: 2 for p in craft.PARTS[thing]}
    if [p for p in tiers if p != "fitting"] != list(craft.PARTS[thing]):
        c.fact(f"The {it['name']} is not put together in a way that would come apart whole.")
        return
    c.pass_time(20 * len(craft.PARTS[thing]), "work")
    if c.seen.cut in ("dead", "rescued"):
        return
    got = []
    for p in craft.PARTS[thing]:
        if broken and (p in HANDLES or p == "stave"):
            continue
        d, name = m.get("made_of", {}).get(p, {}), f"{thing} {p}"
        t = tiers.get(p, 2)
        smithed = p in METAL and thing not in WOODEN
        wood = it["material"] if it["material"] in gear.WOODS else next((x for x in gear.WOODS if x in f"{it['material']} {it['name']}"), "")
        iid = w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes) VALUES(?,'part',?,'place',?,'',?,?,?)", d.get("name") or craft.named(t, name),
                  d.get("tags") or json.dumps(["head", name.replace(" ", "")] if p == "head" and smithed else []), w.here, d.get("owner") if d.get("owner") not in (None, "") else it["owner"] or "player", d.get("material") or ("steel" if smithed else wood),
                  f"{craft.TIERS[t]} work" + (f", by {d['by'] if d else m['maker']}" if (d.get("by") if d else m.get("maker")) else "")).lastrowid
        record(w, iid, tier=t, kind=name, plain=d.get("plain") or max(5, round(m.get("plain", 60) / (len(tiers) or 1))), parts={}, maker=d.get("by", "") if d else m.get("maker", ""))
        if d.get("gear"):
            gear.put(w, iid, d["gear"])
        got.append(iid)
    from . import owners
    owners.became(w, it["id"], *got)
    w.x("UPDATE items SET qty=qty-1 WHERE id=?", it["id"])
    for iid in got:
        into_hands(w, w.one("SELECT * FROM items WHERE id=?", iid), 1)
    c.fact(f"You take the {it['name']} apart, and nothing is spoiled: {', '.join(w.val('SELECT name FROM items WHERE id=?', i) for i in got)}." if not broken else f"You save what is sound of the {it['name']}: {', '.join(w.val('SELECT name FROM items WHERE id=?', i) for i in got)}.")
    c.line(f"{w.me['name']} takes the {it['name']} apart.")


# ------------------------------------------------------------ what there is in the world from the start
def old(w):
    return not w.val("SELECT 1 FROM recipes WHERE id='fit-sword'")


def shelf(n):
    """Loose parts for a smith to sell: rows for the table of prices."""
    r = random.Random(n["id"])
    return [dict(id=f"part-{n['id']}-{i}", name=name, kind="part", copper=round(p * r.uniform(.85, 1.25)), place=n["home"], seller=n["id"], stock=r.randint(1, 3), tags=json.dumps(["head", name.replace(" ", "")] if "head" in name else []), known=0, material="steel")
            for i, (name, p) in enumerate(STOCK)]


def smith(n):
    return "smith" in n["trade"].lower() + (n["roles"] or "") and n["age"] >= 18 and not re.search(r"apprentice|striker|boy|girl|daughter|son\b|wife|widow", n["trade"].lower())


def upgrade(w):
    """Ways of fitting things together, loose parts on the smiths' shelves, and working lives for everybody who makes things."""
    knows = set(KNOWN.get(callings.like(w.get("trade", "woodworker")), ()))
    for t, names in craft.PARTS.items():
        w.x("INSERT INTO recipes(id,name,hours,dc,dc_unknown,materials,tools,output,known,teachers,sell,note) VALUES(?,?,?,11,15,'{}','[]',?,?,'[]',0,'')", f"fit-{t}", f"{t} fitting", .5 * len(names), f"{t} fitting", int(t in knows))
    base = w.get("base")
    for n in w.all("SELECT * FROM npcs WHERE COALESCE(doing,'')<>'dead' ORDER BY id"):
        if smith(n) and n["home"]:
            at = w.val("SELECT place FROM prices WHERE seller=? AND kind<>'service' LIMIT 1", n["id"]) or n["home"]
            for g in shelf(n):
                if not w.val("SELECT 1 FROM prices WHERE seller=? AND name=?", n["id"], g["name"]):
                    w.x("INSERT INTO prices(id,name,kind,copper,place,seller,stock,tags,known,material) VALUES(?,?,?,?,?,?,?,?,?,?)", g["id"], g["name"], g["kind"], g["copper"], at, g["seller"], g["stock"], g["tags"], 0, g["material"])
                    if base:
                        base["stock"][g["id"]] = g["stock"]
    if base:
        w.set("base", base)
    craft.lives_led(w)
