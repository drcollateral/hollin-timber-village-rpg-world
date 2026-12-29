"""How well a thing is made, and how the player gets better. All of it is decided here, by dice and by facts about the work.

Finishing a piece always gives you the piece. One roll, when it is finished, says how good it is:
    2d10 + the craft it belongs to (crafts.py) + how the work went (-2 to +2) + one for each thing that was right about the work, against the difficulty of the piece.
Your skill sets how high you can go: excellent work needs a skilled hand, superb an expert, masterwork a master. A natural 20 with everything right is the only way to perfect.
A thing made of several parts has a roll for each, and then one for fitting them together. It is perfect only if every one of those is."""
import json

from . import gear, manifest, mastery, rules, social

TIERS = ("crude", "poor", "plain", "good", "fine", "excellent", "superb", "masterwork", "perfect")
MASTERWORK, PERFECT = 7, 8
WAGE = (.5, .8, 1, 1.1, 1.2, 1.25, 1.3, 1.4, 1.4)  # what the shop allows you for a piece made from its own stock
SKILLED, EXPERT, MASTER, PRACTISED, TOP = 5, 7, 8, 5, 10
NEED = (10, 15, 25, 40, 60, 90, 130, 180, 240, 300)  # hours of practice from each level to the next
POINT, DAILY = 4, 3                          # other skills: hours one try is worth when it comes off, and tries that count in a day. Hunting also counts by the hour
CLEAR, NEAR = 5, -2                          # by how much a try comes off well, or only just fails
EDGED = {"carve", "chisel", "cut", "gouge", "plane", "saw", "shape"}
RIGHT = dict(wood="choice wood", edges="keen edges", light="daylight", clear="rested, fed and warm", care="unhurried", practised="a piece you know well")


def word(level):
    return ("untried", "a beginner", "a beginner", "capable", "capable", "skilled", "skilled", "expert", "a master", "a master", "a grand master")[max(0, min(TOP, level))]


# ------------------------------------------------------------ getting better
def practise(w, skill, hours, c):
    """Every craft feeds handiness as well, even one that has nothing left to teach."""
    from . import crafts
    if hours > 0:
        _add(w, skill, hours, c)
        if skill in crafts.ALL:
            _add(w, crafts.OVER, hours / crafts.SHARE, c)


def _add(w, skill, hours, c):
    me = w.me
    level = me["skills"].get(skill)
    if level is None or level >= TOP:
        return
    done = me.setdefault("practice", {}).get(skill, 0) + hours
    while level < TOP and done >= NEED[level]:
        done -= NEED[level]
        level += 1
        c.rolls.append(f"{skill.capitalize()} is now {level}: you are {word(level)}")
    me["skills"][skill], me["practice"][skill] = level, round(done, 3 if hours < 1 else 2)
    w.set("player", me)


def lesson(r, hard):
    """How much of its full worth a try teaches, by how it went. A failure still teaches; what comes off teaches more, and most of all when it was hard and came off well."""
    return 1.25 if hard and r["margin"] >= CLEAR else 1 if r["ok"] else .75 if r["margin"] >= NEAR else .5


def learned(got, spent, r, hard, easy=False, taught=0):
    """(hours of practice, the day's tries as they stand after). It counts as one of the day's tries or by the time it took, whichever teaches more, and never both.
    The day's best tries are the ones that count: once there are enough, a better one takes the place of the worst, for the difference. So nothing is lost by failing first.
    Hours beside somebody who is showing them how pay by the clock, however easy it is and however it goes. taught: 1, or a quarter more beside a master.
    got is what each of them was worth; older saves have only how many there were, and those were all worth the same."""
    got = [POINT] * got if isinstance(got, int) else list(got)
    full = POINT * lesson(r, hard)
    as_try = 0 if easy else full - (min(got) if len(got) >= DAILY else 0)
    by_time = spent / 60 * (taught or min(1, lesson(r, hard)) * (1.25 if hard else .5 if easy else 1))
    if by_time >= as_try:
        return by_time, got
    return as_try, sorted([*got, full], reverse=True)[:DAILY]


def tried(w, skill, dc, c, r, spent=0, taught=0):
    """A real try at something teaches a little, a few times a day. Things too easy for you teach nothing.
    Where the time is what teaches, as in hunting, spent is the minutes it took."""
    from . import crafts
    if skill in crafts.ALL and not taught:  # learned at the work, by the hour
        return
    today, log, level = rules.day(w.minute), w.get("tried", {}), w.me["skills"].get(skill, 0)
    if log.get("day") != today:
        log = {"day": today}
    was = log.get(skill, [])
    hours, got = learned(was, spent, r, dc >= level + 9, dc < 6 + level or skill in crafts.ALL, taught)
    if hours > 0:
        if got != was:
            log[skill] = got
            w.set("tried", log)
        practise(w, skill, hours, c)


def bench_hours(w, hours, dc, c, r, skill, others=()):
    """Hours at the work. You learn faster beside a master of the craft, from work that stretches you, and from work that goes as it should.
    Where other crafts have a part in a thing, a quarter of the time goes to each of them."""
    for s, share in [(skill, 1 - .25 * len(others)), *((x, .25) for x in others)] if len(others) < 4 else [(skill, 1)]:
        practise(w, s, hours * share * min(1, lesson(r, False)) * (1.25 if beside(w, s) else 1) * (1.25 if dc >= w.me["skills"][s] + 9 else 1), c)


def beside(w, skill):
    from . import crafts
    return crafts.beside(w, skill)


def skills(w):
    """Those that have been used first, with the crafts together under handiness, and those never tried at the end."""
    from . import crafts
    me = w.me
    out = [dict(name=k, level=v, word=word(v), done=100 if v >= TOP else round(100 * me.get("practice", {}).get(k, 0) / NEED[v]), under=k in crafts.ALL, used=bool(v or me.get("practice", {}).get(k)) or k == crafts.OVER) for k, v in me["skills"].items()]
    for x in out:
        if x["used"] and not x["level"]:
            x["word"] = "just begun"
    order = {k: n for n, k in enumerate((crafts.OVER, *crafts.ALL))}
    out = sorted((x for x in out if x["name"] in order), key=lambda x: (not x["used"], order[x["name"]])) + [x for x in out if x["name"] not in order]
    ways = [dict(name=k, level=x["level"], word=word(x["level"]), done=100 if x["level"] >= TOP else round(100 * x["hours"] / NEED[x["level"]]), under=False, used=True) for k, x in me.get("ways", {}).items()]
    return [x for x in out if x["used"]] + ways + [x for x in out if not x["used"]]


# ------------------------------------------------------------ what was right about the work
def _pieces(w):
    return w.get("pieces", {})


def stuff_of(items):
    """What a piece of work is made of, in a word."""
    ws = {x for i in items for x in gear.words(f"{i['name']} {i['material'] or ''} {i['tags'] or ''}")}
    return "wood" if ws & set(gear.WOODS) else "bone" if ws & {"bone", "horn", "antler"} else "leather" if ws & {"leather", "hide", "boot", "shoe"} else "cloth" if ws & {"wool", "linen", "canvas", "cloth", "hemp", "blanket", "shirt", "coat"} else "wood"


def choose_wood(w, jid, careful, c, stuff="wood", skill="woodwork"):
    """Picking over the stuff before anything is done to it. Wood is for somebody who knows timber, and the rest for those who work in it."""
    r = c.roll("wood", "timber" if skill == "woodwork" else skill, 12, f"Choosing the {stuff}", 2 if careful else 0)
    luck = 1 if r["margin"] >= 3 else -1 if r["margin"] <= -5 else 0
    if skill == "woodwork" and luck > 0:
        from . import feats
        feats.saw(w, c, "chose", r, careful=bool(careful))
    p = _pieces(w)
    p[str(jid)] = dict(wood=luck, hours=0, edges=0, light=0, clear=0, care=0, **({} if stuff == "wood" else {"stuff": stuff}))
    w.set("pieces", p)
    c.fact({1: "The wood is a choice piece, straight and clean." if stuff == "wood" else f"The {stuff} is choice, sound all through.", 0: f"The {stuff} is ordinary and will do.", -1: f"The {stuff} has a fault in it that you do not see until you have begun."}[luck])


def known_stuff(w, jid, stuff, t, c):
    """The same for stuff that has a quality of its own, as a bone has. Good stuff helps and bad stuff hinders, and nothing much comes of what is really bad."""
    p = _pieces(w)
    p[str(jid)] = dict(wood=(-2, -1, 0, 1, 1)[min(t, 4)], more=int(t >= 4), own=t, hours=0, edges=0, light=0, clear=0, care=0, **({} if stuff == "wood" else {"stuff": stuff}))
    w.set("pieces", p)
    c.fact(f"The {stuff} is of {TIERS[t]} quality.")


def before(w):
    """How things stand as a stretch of work begins."""
    me = w.me
    return dict(edges=w.get("edge", 40) >= 50, light=rules.light(w, w.minute) == "daylight",
                clear=me["fatigue"] < 50 and me["hunger"] < 40 and me["thirst"] < 60 and me.get("cold", 0) < 20 and me.get("stage", -1) < 0)


def worked(w, jid, hours, was, careful, cuts=True):
    p = _pieces(w)
    d = p.setdefault(str(jid), dict(wood=0, hours=0, edges=0, light=0, clear=0, care=0))
    d["hours"] += hours
    for k, v in dict(**was, care=careful).items():
        d[k] += hours if v else 0
    w.set("pieces", p)
    dull(w, hours if cuts else 0)


def dull(w, hours):
    w.set("edge", max(0, round(w.get("edge", 40) - 10 * hours, 1)))


def right(w, j):
    """Which of the six hold. Those about the working count if they held for at least half the hours."""
    d = _pieces(w).get(str(j["id"]), {})
    h = d.get("hours", 0)
    out = [k for k in ("edges", "light", "clear", "care") if h and d.get(k, 0) >= h / 2]
    if d.get("wood", 0) > 0:
        out.insert(0, "wood")
    if w.get("made", {}).get(j["output"], 0) >= PRACTISED:
        out.append("practised")
    return out, min(0, d.get("wood", 0)) + d.get("more", 0)


# ------------------------------------------------------------ the finish
def tier(level, natural, margin, all_right):
    """level: in the craft that makes it. natural: the two dice alone, 2 to 20."""
    best = best_of(level)
    if natural == 20:
        return PERFECT if level >= MASTER and all_right else best
    t = sum(margin >= m for m in (-6, 0, 6, 11, 14, 17))
    if level >= MASTER and natural >= 26 - level and t >= 4:  # 18 or more for a new master, 16 for the best there is
        return MASTERWORK
    t = min(t, best)
    return min(t, 1) if natural == 2 else t


def finish(w, j, rec, went, c):
    good, fault = right(w, j)
    own = _pieces(w).get(str(j["id"]), {}).get("own", 9)
    most = own + 2 if own < 2 else PERFECT  # as with a bad part in a thing made of several
    made_tools = [i for i in manifest.carried(w) + manifest.items_at(w, w.here) if str(i["id"]) in w.get("gear", {}) and set(json.loads(i["tags"])) & set(json.loads(j["tools"]))]
    tools = gear.helps(w, made_tools)
    for i in made_tools:
        gear.used(w, i)
    from . import crafts
    skill, others = crafts.of_rec(w, rec, j["material"])
    level = w.me["skills"][skill]
    names, done = parts_for(w, rec["id"], j["output"]), w.get("fitted", {}).get(str(j["id"]), {})
    first = next((p for p in names if p not in done), "")
    by = crafts.by_part(names, skill, others)
    r = c.roll("finish", by.get(first, skill), j["dc"], f"The finish of the {j['output']}" if not names else "Fitting it all together" if first == "fitting" else f"The {first} of the {j['output']}", len(good) + fault + max(-2, min(2, went)) + tools, False)
    natural = sum(r["dice"])
    t = tier(w.me["skills"][by.get(first, skill)], natural, r["margin"], len(good) == len(RIGHT))
    if not rec["known"]:  # you cannot do better than you understand
        t = min(t, 3 if teacher(w, rec) or natural == 20 else 2)
    t = min(t, most)
    parts = names
    j["parts"] = {first: t, **done} if parts else {}
    c.rolls[-1] += f": {TIERS[t]}" + (f" (in your favour: {', '.join(RIGHT[k] for k in good)})" if good else "") + (" (a natural 20)" if natural == 20 else "")
    for part in (p for p in parts if p not in j["parts"]):
        r = c.roll(f"finish {part}", by[part], j["dc"], "Fitting it all together" if part == "fitting" else f"The {part}", len(good) + fault + max(-2, min(2, went)) + tools, False)
        q = tier(w.me["skills"][by[part]], sum(r["dice"]), r["margin"], len(good) == len(RIGHT))
        j["parts"][part] = q if rec["known"] else min(q, 3 if teacher(w, rec) or sum(r["dice"]) == 20 else 2)
        c.rolls[-1] += f": {TIERS[j['parts'][part]]}"
    rest = [x for x in others if x not in by.values()] if c else []
    for x in rest:  # stuff of another craft that is no part with a name of its own
        r = c.roll(f"finish {x}", x, j["dc"], f"The {crafts.WORD[x]} of the {j['output']}", len(good) + fault + max(-2, min(2, went)) + tools, False)
        q = tier(w.me["skills"][x], sum(r["dice"]), r["margin"], len(good) == len(RIGHT))
        j["parts"] = {**(j["parts"] or {crafts.WORD[skill]: t}), crafts.WORD[x]: q if rec["known"] else min(q, 3 if teacher(w, rec) or sum(r["dice"]) == 20 else 2)}
        c.rolls[-1] += f": {TIERS[j['parts'][crafts.WORD[x]]]}"
    parts = (*parts, *(p for p in j["parts"] if p not in parts))
    if len(parts) > 1:
        j["parts"] = {p: j["parts"][p] for p in parts}
        t = whole(list(j["parts"].values()))
        c.rolls.append(f"The {j['output']} as a whole: {TIERS[t]}")
    made = w.get("made", {})
    made[j["output"]] = made.get(j["output"], 0) + 1
    w.set("made", made)
    p = _pieces(w)
    if (stuff := p.pop(str(j["id"]), {}).get("stuff")):
        c.rolls[:] = [x.replace("choice wood", f"choice {stuff}") for x in c.rolls]
    w.set("pieces", p)
    study(w, rec, need(rec) * (1 if natural == 20 else .1), c)
    from . import feats
    feats.saw(w, c, "finished", r, tier=t, hours=j["hours"], parts=max(1, len(parts)), known=bool(rec["known"]), right=len(good), choice="wood" in good, stuff=crafts.main_stuff(rec, j["material"], skill), crafts=1 + len(others), made_by=skill)
    return t


# ------------------------------------------------------------ things made of parts
PARTS = dict(sword=("blade", "guard", "grip", "pommel"), knife=("blade", "handle"), dagger=("blade", "guard", "grip", "pommel"), axe=("head", "haft"), hatchet=("head", "haft"), spear=("head", "shaft"),
             drawknife=("blade", "handles"), chisel=("blade", "handle"), chisels=("blades", "handles"), gouge=("blade", "handle"), saw=("blade", "handle"), plane=("iron", "body"), mallet=("head", "handle"),
             stool=("seat", "legs"), ladder=("rails", "rungs"), yoke=("beam", "bows"), box=("body", "lid"), bow=("stave", "string"), broom=("head", "handle"))


def parts_for(w, rid, name):
    """What a thing is made of, the part that matters most first, and last of all the fitting together. Nothing for a thing that is all one piece."""
    own = tuple(w.get("parts", {}).get(rid) or PARTS.get((_w(name) or [""])[-1], ()))
    return (*own, "fitting") if own else ()


def fitted(w, jid, output, main, it):
    """A part that was made already keeps the quality it has, and is not made again."""
    names = parts_for(w, "", output)
    if len(names) > 2:
        t = quality(w, it)
        done = w.get("fitted", {})
        done.setdefault(str(jid), {})[names[0 if main else 1]] = 2 if t is None else t
        w.set("fitted", done)


def whole(tiers):
    """The first part decides, but a thing is never more than two levels above the worst part or the fitting, and it is perfect only if every one is."""
    t = min(tiers[0], min(tiers) + 2)
    return PERFECT if min(tiers) == PERFECT else min(t, MASTERWORK)


def parts_of(w, it):
    """How good each part of a thing is, for things with more than one."""
    m = w.get("worth", {}).get(str(it["id"]))
    if m:
        p = m.get("parts") or {}
        return p if len(p) > 1 else {}
    t, names = quality(w, it), parts_for(w, "", it["name"])
    if t is None or len(names) < 2:
        return {}
    r = rules.rng(w, "parts", it["name"], t)
    return {names[0]: t, **{n: max(0, min(4, t + r.choice((-2, -1, -1, 0, 0, 1)))) for n in names[1:]}}


# ------------------------------------------------------------ other people's work
CRAFTS = dict(  # what each craft turns out: name, kind, tags, material, plain price in copper
    smith=(("knife", "tool", ["cut", "carve"], "steel and ash", 110), ("drawknife", "tool", ["shape"], "steel and ash", 160), ("chisel", "tool", ["chisel"], "steel and ash", 90),
           ("knife blade", "part", [], "steel", 60), ("axe head", "part", ["head", "axehead"], "steel", 70), ("spear head", "part", ["head", "spearhead"], "steel", 55)),
    woodwright=(("small box", "container", [], "pear", 80), ("bowl", "tool", [], "sycamore", 40), ("stool", "tool", [], "larch and ash", 90)),
    basketmaker=(("basket", "container", [], "willow", 50),), weaver=(("wool blanket", "clothing", ["warm"], "wool", 220),))
LIKE = dict(smith="smith", wright="woodwright", carpenter="woodwright", joiner="woodwright", cooper="woodwright", turner="woodwright", bowyer="woodwright", basket="basketmaker", weaver="weaver")


def craft_of(n):
    roles = json.loads(n["roles"] or "[]")
    craft = next((r for r in roles if r in CRAFTS), None)
    if not craft and not roles and n["age"] >= 18:
        craft = next((c for word, c in LIKE.items() if word in n["trade"].lower()), None)
    return craft


def maker(w, n):
    """(craft, level) for somebody who makes things, or None. A level not given comes of the life they have led (mastery.py)."""
    craft = craft_of(n)
    if not craft:
        return None
    return craft, _level(w, n, craft)


def _level(w, n, craft):
    known = w.get("makers", {})
    if n["id"] not in known:
        known[n["id"]] = mastery.begin(w, n, craft)
        w.set("makers", known)
    return known[n["id"]]


def hand(w, n):
    """How good somebody's hands are at the one thing they can do, whatever that is, or None."""
    m = maker(w, n)
    return m[1] if m else _level(w, n, "their own") if w.get("skilled", {}).get(n["id"]) else None


def best_of(level):
    return MASTERWORK if level >= MASTER else 6 if level >= EXPERT else 5 if level >= SKILLED else 4  # as high as these hands can go


def lives_led(w):
    """Give every maker a working life. A level the player may have met with stands; the rest are what their lives have made them."""
    from . import build
    settled = build.load_seed()["makers"]
    for nid, level in w.get("makers", {}).items():
        n = w.npc(nid)
        if not n or nid in w.get("working", {}):
            continue
        craft, met = craft_of(n) or "their own", nid in settled or n["known_name"] or n["knows_player"]
        now = mastery.begin(w, n, craft, level if met else None)
        if met:
            continue
        w.set("makers", {**w.get("makers", {}), nid: now})
        for i in w.all("SELECT * FROM items WHERE owner=? AND holder_type='npc' AND holder_id=? AND notes LIKE ?", nid, nid, f"% work, by {n['name']}"):
            if quality(w, i) > best_of(now):  # nobody has seen it, and those hands could not have made it
                w.x("DELETE FROM items WHERE id=?", i["id"])
                w.x("DELETE FROM memories WHERE npc_id=? AND kind='past' AND text LIKE 'You made a % that came out %'", nid)
                w.x("DELETE FROM facts WHERE text LIKE ? AND (SELECT COUNT(*) FROM fact_holders WHERE fact_id=facts.id)<2", f"{n['name']} has made a % as good as anybody has ever seen.")
        years_past(w, nid)


def others_piece(w, r, level, name, dc, tries=0):
    """A piece of somebody else's work, by the same rules as the player's own: a roll for every part and for the fitting. (tier, parts)
    Everyday work is never perfect. tries: how often they may begin again on one piece they have agreed to give everything they have."""
    if tries:
        return max((_piece(w, r, level, name, dc, len(RIGHT)) for _ in range(tries)), key=lambda x: x[0])
    t, parts = _piece(w, r, level, name, dc, r.randint(2, len(RIGHT)))
    return min(t, MASTERWORK), {p: min(q, MASTERWORK) for p, q in parts.items()}


def _piece(w, r, level, name, dc, right):
    parts = {}
    for p in parts_for(w, "", name) or ("",):
        natural = r.randint(1, 10) + r.randint(1, 10)
        parts[p] = tier(level, natural, natural + level + right - dc, right == len(RIGHT))
    return whole(list(parts.values())), parts if len(parts) > 1 else {}


def _best_try(w, n, week):
    """The one piece a maker took most care over that week."""
    craft, level = maker(w, n)
    r = rules.rng(w, "making", n["id"], week)
    what = r.choice(CRAFTS[craft])
    t, parts = others_piece(w, r, level, what[0], 12)
    return t, what, parts


def _keep(w, n, t, what, parts):
    name, kind, tags, material, plain = what
    iid = w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes) VALUES(?,?,?,'npc',?,'pack',?,?,?)",
              named(t, name), kind, json.dumps(tags), n["id"], n["id"], material, f"{TIERS[t]} work, by {n['name']}").lastrowid
    w.set("worth", {**w.get("worth", {}), str(iid): dict(tier=t, kind=name, plain=plain, parts=parts, maker=n["name"])})
    gear.forge(w, iid, name, t, material, metal_made=True, parts=parts)
    w.x("INSERT INTO memories(npc_id,minute,kind,text) VALUES(?,?,'past',?)", n["id"], w.minute,
        f"You made a {name} that came out {TIERS[t]}, far better than your everyday work, and you have it by you still. A plain one goes for {rules.money(plain)}. What you would take for this one is up to you.")
    if t >= MASTERWORK:
        social.add_fact(w, f"{n['name']} has made a {name} as good as anybody has ever seen.", 0, [n["id"]], [n["id"]])


def _has_one(w, n):
    return any(str(i["id"]) in w.get("worth", {}) and i["notes"].endswith(f", by {n['name']}") for i in w.all("SELECT id,notes FROM items WHERE owner=? AND qty>0", n["id"]))


def makers_week(w):
    """Everyday work is on the shelves already. Now and then a maker turns out something too good for the shelf, and keeps it by them."""
    mastery.week(w)
    for n in w.all("SELECT * FROM npcs WHERE place<>'' AND doing<>'dead' ORDER BY id"):
        if maker(w, n) and not _has_one(w, n):
            t, what, parts = _best_try(w, n, w.minute // 10080)
            if t >= 5:
                _keep(w, n, t, what, parts)


def years_past(w, only=None):
    """The best thing each maker still has from the last year, if any of it was good enough to keep."""
    for n in w.all("SELECT * FROM npcs ORDER BY id"):
        if (only is None or n["id"] == only) and maker(w, n) and not _has_one(w, n):
            t, what, parts = max((_best_try(w, n, -k) for k in range(1, 53)), key=lambda x: x[0])
            if t >= 5:
                _keep(w, n, t, what, parts)


def named(t, output):
    return output if t == 2 else f"{TIERS[t]} {output}"


def plain_price(w, j):
    return w.val("SELECT sell FROM recipes WHERE id=?", j["recipe"]) or 10 * j["hours"]


HAS_QUALITY = {"part", "tool", "clothing", "container", "fixture"}


def quality(w, it):
    """How well a thing was made: an index into TIERS, or None for food and raw stock. The player's own work was graded at its finish.
    Everything else was made by somebody else before now. The dice settled that once, from the world's seed, and it is written down when first seen, so that it
    stays the same whoever owns the thing later."""
    m = w.get("worth", {}).get(str(it["id"]))
    if m:
        return m["tier"]
    seen = w.get("graded", {})
    if it["kind"] not in HAS_QUALITY and not (it["kind"] == "material" and _part(it) or it["kind"] in ("material", "food") and str(it["id"]) in seen):
        return None
    if str(it["id"]) in seen:
        return seen[str(it["id"])]
    t = rules.rng(w, "quality", it["id"]).choices(range(5), (5, 20, 45, 22, 8))[0]  # crude to fine; masterwork is never just lying about
    if it["owner"] not in ("", "player"):  # people who live by their tools do not keep bad ones
        t = max(t, 2)
    w.set("graded", {**seen, str(it["id"]): t})
    return t


def _part(it):
    from . import parts
    return parts.split(it["name"])


def edge_word(w, it):
    """The state of the edge, for things that have one."""
    if not EDGED & set(json.loads(it["tags"] or "[]")):
        return ""
    e = w.get("gear", {}).get(str(it["id"]), {}).get("keen", w.get("edge", 40))
    return "keen edge" if e >= 50 else "dull edge" if e >= 15 else "blunt"


def grade(w, it):
    """The plain facts about a thing in the hand, in the game's own terms. None if it has no quality."""
    t = quality(w, it)
    if t is None:
        return None
    wear = "sound" if it["cond"] > 70 else "worn" if it["cond"] > 35 else "in poor repair"
    return ", ".join(x for x in (f"{TIERS[t]} quality", wear, edge_word(w, it)) if x)


def seen_as(w, it, npc=None):
    """What anyone can see of a made thing. What it is worth is for each person to decide; no rule here says who wants what."""
    m = w.get("worth", {}).get(str(it["id"]))
    t = quality(w, it)
    if t is None:
        return ""
    feel = gear.tell(w, it, True) + " " if npc and any(x in npc["trade"].lower() + npc["roles"] for x in ("smith", "woodwright", "hunter", "bowyer", "soldier", "trapper", "carpenter")) else ""
    look = ("It is crude: it barely does its job.", "It is poor work, and it shows.", "It is plain, sound work.", "It is good work, better than most.", "It is fine work.", "It is excellent work, from a skilled hand.", "It is superb work. Few people could make its equal.",
            "It is a masterwork. You may never have held a better one.", "It is perfect. There is no fault in it anywhere, and you have never seen that before.")[t]
    price = f"A plain {m['kind']} goes for about {rules.money(m['plain'])}. " if m and "plain" in m else ""
    return (f"{feel}{price}{look} What it is worth to you is your own affair: whether you have any use for one, whether you are somebody who cares about such a thing, "
            "and what else that money has to do. Most people want what does the job, and pay what the job is worth, however well a thing is made. ")


def renown(w, name, t):
    """People who see a masterwork talk about it."""
    if t >= MASTERWORK:
        seen = [n["id"] for n in w.present()]
        if seen:
            social.add_fact(w, f"{w.me['name']} made a {name} that is as good as anybody here has ever seen.", 0, seen, ["player"])


# ------------------------------------------------------------ knowing how
FILLER = {"a", "an", "the", "small", "simple", "plain", "new", "wooden", "wood", "little", "some", "good", "of", "one", "my", "own"}


def _w(s):
    return [x for x in "".join(ch if ch.isalpha() else " " for ch in s.lower()).split() if x not in FILLER]


def same(detail, rec):
    """Whether what the player describes is a thing there is already a way of making."""
    d, names = _w(detail), [_w(rec["name"]), _w(rec["output"])]
    return bool(d) and any(n and d[-1].rstrip("s") == n[-1] and set(d[:-1]) <= set(names[0] + names[1]) for n in names)


def method(w, target, detail, a):
    """The way of making something: one the player knows, one they do not, or one nobody here has and they must invent."""
    if target.startswith("r:"):
        rec = w.one("SELECT * FROM recipes WHERE id=?", target[2:])
        if rec:
            return rec
    if not _w(detail):
        return None
    for rec in w.all("SELECT * FROM recipes"):
        if same(detail, rec):
            return rec
    dc = max(8, rules.DIFFICULTY[a.difficulty])
    hours = max(.5, min(80, a.hours or 4))
    name = " ".join(detail.lower().split()).removeprefix("a ").removeprefix("an ").removeprefix("the ")
    rid = f"own{w.val('SELECT COUNT(*) FROM recipes')}"
    return dict(id=rid, name=name, hours=hours, dc=dc, dc_unknown=dc + 4, materials=json.dumps({m: 1 for m in a.materials if m}),
                tools=json.dumps([t for t in a.tools if t]), output=name, known=0, teachers="[]", sell=10 * hours, note="", new=True, parts=[p.strip().lower() for p in a.parts if p.strip()][:6])


def keep(w, rec):
    if rec.pop("new", None):
        cols = ("id", "name", "hours", "dc", "dc_unknown", "materials", "tools", "output", "known", "teachers", "sell", "note")
        if len(rec.get("parts") or []) > 1:
            w.set("parts", {**w.get("parts", {}), rec["id"]: rec["parts"]})
        w.x(f"INSERT INTO recipes({','.join(cols)}) VALUES({','.join('?' * len(cols))})", *(rec[k] for k in cols))


def need(rec):
    """Hours of being shown how. Working it out alone takes about three times as long."""
    return max(3, rec["hours"] * 2)


def ready(w, rec):
    from . import crafts
    return w.me["skills"][crafts.of_rec(w, rec)[0]] >= rec["dc"] - 9


def can_teach(w, npc, rec):
    if rec["id"].startswith("fit-"):  # whoever makes such a thing knows how it goes together
        from . import people
        return people.can_make(w, npc, rec["id"][4:]) is not None
    return npc["id"] in json.loads(rec["teachers"]) or same(w.get("skilled", {}).get(npc["id"], ""), rec)


def teacher(w, rec):
    L = w.get("lessons", {})
    n = w.npc(L.get(rec["id"]) or next((who for thing, who in L.items() if thing.startswith("thing:") and same(thing[6:], rec)), ""))
    return n if n and n["place"] == w.here and any(p["id"] == n["id"] for p in w.present()) else None


def grasp(w, rec):
    return min(1, w.get("learning", {}).get(rec["id"], 0) / need(rec))


def study(w, rec, hours, c):
    """Get nearer to knowing how. Hands that are not ready for it learn at half the pace."""
    if rec["known"] or hours <= 0:
        return
    L = w.get("learning", {})
    L[rec["id"]] = round(L.get(rec["id"], 0) + hours * (1 if ready(w, rec) else .5), 2)
    w.set("learning", L)
    if L[rec["id"]] >= need(rec):
        w.x("UPDATE recipes SET known=1 WHERE id=?", rec["id"])
        rec["known"] = 1
        c.rolls.append(f"You know how to make this now: {rec['name']}")
        c.fact(f"You understand now how a {rec['name']} is made{': ' + rec['note'] if rec['note'] else ''}.")


def look_over(w, it, c):
    """A finished example teaches a little, once."""
    done = w.get("looked", [])
    for rec in w.all("SELECT * FROM recipes WHERE known=0"):
        if rec["id"] not in done and it["kind"] != "material" and same(it["name"], rec):
            w.set("looked", done + [rec["id"]])
            c.fact(f"You look at how it is put together, and see something of how a {rec['name']} might be made.")
            study(w, rec, need(rec) * .1, c)
            return
