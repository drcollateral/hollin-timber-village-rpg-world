"""What a weapon or tool is like in use. Each kind has its own qualities; how well it was made, and from what, decides each of them.

A quality runs from -3 to +3, and 0 is a plain sound one. The grade sets the level and dice spread it, so two fine spears differ,
and only a perfect one has no weak point. The player is told in words, and only what using or looking has shown them."""
import random
import re

from . import rules

TIER_LEVEL = (-2, -1, 0, .7, 1.3, 1.6, 1.8, 2, 3)     # one for each of craft.TIERS
PERFECT = 8
PART = dict(grip=("grip", "handle", "handles", "haft", "shaft"), tough=("shaft", "haft", "handle", "handles", "stave"), guard=("guard",), hit=("pommel", "fitting"), quiet=("string",))  # which part each quality comes from; the main one if not listed
# what each quality does: hit = aim, guard = quickness and defence, force = depth of a wound (or work done), keeps = how long an edge lasts,
# tough = whether it breaks, grip = whether it slips, range = how far it carries, quiet = how little it startles


def _f(words, base, reach, skill, how, cap, **names):
    return dict(words=words.split(), base=base, reach=reach, skill=skill, how=how, cap=cap, names=names)


FORMS = dict(
    knife=_f("knife dagger blade chisel", 1, 0, "fighting", "edge", 5, hit="balance", guard="handling", force="bite", keeps="edge", tough="toughness", grip="grip"),
    sword=_f("sword", 3, 1, "fighting", "edge", 5, hit="balance", guard="handling", force="bite", keeps="edge", tough="toughness", grip="grip"),
    spear=_f("spear pike pitchfork javelin", 2, 2, "fighting", "edge", 5, hit="balance", guard="handling", force="point", keeps="edge", tough="shaft", grip="grip"),
    axe=_f("axe hatchet adze billhook", 3, 1, "fighting", "edge", 5, hit="balance", guard="handling", force="bite", keeps="edge", tough="haft", grip="grip"),
    staff=_f("staff stick pole", 1, 2, "fighting", "blunt", 4, hit="balance", guard="handling", force="weight", tough="toughness", grip="grip"),
    club=_f("club cudgel mallet hammer maul", 2, 1, "fighting", "blunt", 5, hit="balance", guard="handling", force="weight", tough="toughness", grip="grip"),
    bow=_f("bow longbow", 3, 0, "shooting", "edge", 5, hit="trueness", guard="draw", force="cast", range="carry", tough="toughness", quiet="string"),
    blowpipe=_f("blowpipe blowgun", 0, 0, "shooting", "edge", 1, hit="trueness", force="bore", range="seal", tough="toughness", quiet="breath"),
    sling=_f("sling", 1, 0, "shooting", "blunt", 4, hit="trueness", guard="handling", force="cast", range="carry", tough="toughness"),
    dart=_f("dart bolt", 0, 0, "shooting", "edge", 1, hit="trueness", force="point", tough="toughness"),
    arrow=_f("arrow", 0, 0, "shooting", "edge", 5, hit="trueness", force="point", tough="toughness"),
    tool=_f("plane saw drawknife spokeshave gouge auger borer shave froe", 0, 0, "fighting", "blunt", 3, hit="handling", force="cut", keeps="edge", tough="toughness", grip="grip"),
)
SHOTS = dict(bow="arrow", blowpipe="dart")               # what each one throws
RANGE = dict(bow=50, blowpipe=18, sling=30)
METAL = {"sword": 2, "knife": 2, "axe": 2, "spear": 1, "arrow": 1}   # what an all-wood one lacks in bite
BATCH = {"dart": 12, "arrow": 12}
FAMILY = dict(tube={"blowpipe"}, long={"spear", "staff", "bow", "axe", "arrow"}, heavy={"club", "staff"}, point={"dart", "arrow", "knife", "spear"}, all=set(FORMS))
WOODS = dict(pear=[("tube", dict(hit=1, force=1))], ash=[("long", dict(tough=1, guard=1))], yew=[("long", dict(force=1, range=1))], oak=[("heavy", dict(force=1, tough=1))],
             elder=[("tube", dict(range=1)), ("all", dict(tough=-1))], hazel=[("long", dict(guard=1, force=-1))], larch=[("all", dict(hit=-1))], alder=[("all", dict(tough=-1))],
             birch=[("tube", dict(hit=-1))], sycamore=[("tube", dict(force=1))], driftwood=[("all", dict(hit=-1, tough=-1, range=-1, force=-1, quiet=-1))])
BONES = dict(bone=[("point", dict(force=1)), ("tube", dict(hit=1)), ("all", dict(tough=-1))], antler=[("heavy", dict(force=1)), ("point", dict(tough=1))], horn=[("long", dict(force=1, tough=1)), ("point", dict(force=-1))],
             shell=[("point", dict(force=1)), ("all", dict(tough=-2))])  # hard and light, and it snaps; antler is the tough one, and horn gives and springs back
SAY = dict(hit=("pulls badly to one side", "is a little off true", "runs true", "goes exactly where you mean it to"), guard=("is slow and awkward", "is a little clumsy", "is quick to hand", "moves as if it weighed nothing"),
           force=("has almost no bite", "bites less than it should", "bites well", "bites deeper than you would believe"), keeps=("goes dull almost at once", "dulls quickly", "holds its edge", "hardly seems to dull"),
           tough=("feels ready to give", "has a weakness somewhere", "is sturdy", "feels unbreakable"), grip=("slips in the hand", "is not easy to hold on to", "sits well in the hand", "might have been made for your hand"),
           range=("loses its strength within a few paces", "does not carry far", "carries well", "carries further than any you have known"), quiet=("makes a noise that would wake the dead", "is noisy", "is quiet", "makes hardly a sound"))


def words(name):
    return [x.removesuffix("s") if len(x) > 3 else x for x in re.findall(r"[a-z]+", name.lower())]


def form_of(name):
    if re.search(r"\b(haft|shaft|handle|grip|guard|pommel|stave)s?$", name.lower()):  # part of a weapon is not that weapon
        return "staff" if re.search(r"\b(haft|shaft|stave)$", name.lower()) else None
    for x in reversed(words(name)):
        for f, d in FORMS.items():
            if x in d["words"]:
                return f
    return None


def of(w, it):
    """The qualities of a thing. What was in the world already handles as well as it was made; a plain one has nothing to say for itself."""
    g = w.get("gear", {}).get(str(it["id"])) if it else None
    g = g or dict(form=form_of(it["name"]) if it else None, a={}, uses=9, keen=70)
    if it and g["form"] and not g["a"] and str(it["id"]) not in w.get("worth", {}):
        from . import craft
        t = craft.quality(w, it)
        if t not in (None, 2):
            g = {**g, "a": _make(w, it["id"], g["form"], t, "", None, True, None, craft.parts_of(w, it))["a"]}
    return g


def q(w, it, key, limit=3):
    v = of(w, it)["a"].get(key, 0) - (1 if it and it["cond"] < 35 else 0)
    return max(-limit, min(limit, v))


def put(w, it_id, g):
    w.set("gear", {**w.get("gear", {}), str(it_id): g})


def copy(w, old, new):
    """A part of a stack is as good as the stack it came from."""
    for key in ("gear", "worth", "graded", "plant", "carcass", "alive", "bones", "body"):
        d = w.get(key, {})
        if str(old) in d:
            w.set(key, {**d, str(new): d[str(old)]})


def forge(w, it_id, name, t, material, metal=None, metal_made=False, shaft=None, parts=None):
    """Give a newly made thing its qualities. metal: the qualities of a head or blade that went into it, if any."""
    form = form_of(name)
    if not form:
        return None
    g = _make(w, it_id, form, t, material, metal, metal_made, shaft, parts or {})
    put(w, it_id, g)
    return g


def _make(w, it_id, form, t, material, metal, metal_made, shaft, parts):
    r, a = rules.rng(w, "gear", it_id), {}
    for k in FORMS[form]["names"]:
        made = next((parts[p] for p in PART.get(k, ()) if p in parts), next(iter(parts.values()), t))
        v = TIER_LEVEL[t if t == PERFECT else min(made, PERFECT - 1)] + (0 if t == PERFECT else r.choice((-1, 0, 0, 0, 1)) + r.uniform(-.3, .3))
        for family, change in (WOODS.get(material) or BONES.get(material, [])):
            if form in FAMILY[family]:
                v += change.get(k, 0)
        a[k] = v
    if shaft and shaft["form"] == form:  # fitting a head to what was already made leaves the rest as it was
        a.update({k: v for k, v in shaft["a"].items() if k in a and k not in ("force", "keeps")})
    if metal:  # the head was somebody else's work, and its bite and edge are what that person made them
        a.update({k: metal["a"].get(k, 0) for k in ("force", "keeps") if k in a})
    elif form in METAL and not metal_made:
        a["force"] -= METAL[form]
        if "keeps" in a:
            a["keeps"] -= 2
    a = {k: 3 if t == PERFECT and k not in ("force", "keeps") else max(-3, min(3, round(v))) for k, v in a.items()}
    return dict(form=form, a=a, uses=0, keen=80)


def used(w, it, n=1):
    g = of(w, it)
    if it and str(it["id"]) in w.get("gear", {}):
        g["uses"] = g.get("uses", 0) + n
        put(w, it["id"], g)


def takes_edge(name):
    f = form_of(name)
    return bool(f) and "keeps" in FORMS[f]["names"]


GRINDS = re.compile(r"smith|grinder|cutler|tinker|farrier")
NOT_YET = re.compile(r"apprentice|striker|\bboy|\bgirl|goldsmith|silversmith|son\b|daughter|wife|widow")


def grinder(n):
    """Whether putting an edge on things is this person's own work."""
    return bool(GRINDS.search(n["trade"].lower())) and not NOT_YET.search(n["trade"].lower()) and (n["age"] or 0) >= 16 and n["doing"] != "dead"


def grinding(n):
    """What they ask for it: everybody has a price of their own, and keeps to it."""
    return random.Random("edge " + n["id"]).choice((3, 4, 4, 5))


def dull(w, it, by):
    g = w.get("gear", {}).get(str(it["id"])) or dict(form=form_of(it["name"]), a={}, uses=9, keen=70)
    if g["form"] and "keeps" in FORMS[g["form"]]["names"]:
        g["keen"] = max(0, round(g.get("keen", 70) - by * (1 - .25 * g["a"].get("keeps", 0)), 1))
        put(w, it["id"], g)


def wear(w, it, natural):
    """Hard use costs something. On a very bad roll a weak thing breaks. Returns a line if it does."""
    tough = q(w, it, "tough")
    w.x("UPDATE items SET cond=MAX(1,cond-?) WHERE id=?", max(0, 2 - tough), it["id"])
    if natural <= 4 and it["cond"] < 100 and rules.rng(w, "break", it["id"], w.get("rolls", 0)).randint(1, 10) > 5 + tough * 2 + it["cond"] // 25:
        w.x("UPDATE items SET cond=0,name=?,tags='[]',kind='material' WHERE id=?", "broken " + it["name"], it["id"])
        return f"The {it['name']} breaks."
    return ""


def tell(w, it, expert=False):
    """What the player can say about how it handles: nothing much at a glance, more with use or a trained eye."""
    g = of(w, it)
    if not g["form"] or not g["a"]:
        return ""
    seen = 9 if expert else g.get("uses", 0) + max(w.me["skills"].get(s, 0) for s in ("woodwork", "bonework", "metalwork")) // 3
    order = sorted(g["a"], key=lambda k: (-abs(g["a"][k]), k))
    shown = [k for i, k in enumerate(order) if g["a"][k] and i <= seen]
    if not shown:
        return "In the hand it seems an ordinary one of its kind." if seen >= len(order) else "You would have to use it to know more about it."
    say = "; ".join(f"the {FORMS[g['form']]['names'][k]}: it {SAY[k][(0 if g['a'][k] <= -2 else 1) if g['a'][k] < 0 else (3 if g['a'][k] >= 2 else 2)]}" for k in shown)
    return f"How it handles: {say}." + ("" if seen >= len(order) else " There may be more to it than you have found out.")


def helps(w, things):
    """What the tools in reach add to a piece of work: better ones help a little, bad ones hinder."""
    made = [g["a"] for g in (of(w, i) for i in things) if g["form"] and g["a"]]
    if not made:
        return 0
    v = sum(a.get("force", 0) + a.get("hit", 0) for a in made) / (2 * len(made))
    return 1 if v >= 1.4 else -1 if v <= -1.4 else 0
