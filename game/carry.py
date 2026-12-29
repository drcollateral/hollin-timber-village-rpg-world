"""What the player can carry, what it goes in, and where they last saw what they have left lying.

A thing inside another has that thing's id in `inside`, and is always held by whoever, or lies wherever, the outer thing is. Sizes and weights are
numbers here and words everywhere else."""
import json
import math
import re

from . import craft, land, rules

# how much each kind of container holds, in small things
SPACE = dict(pouch=3, bag=12, satchel=10, haversack=16, knapsack=24, rucksack=24, pack=24, creel=12, quiver=24, sack=20, basket=12, box=12, chest=60, trunk=60, crate=30, barrel=40, bucket=8, bin=40, cupboard=60, coffer=30)
SLUNG = {"pouch", "bag", "satchel", "haversack", "knapsack", "rucksack", "pack", "creel", "quiver"}  # worn over a shoulder or at the waist, so that the hands stay free
SMALL, MIDDLING, LARGE, HUGE = 1, 3, 8, 24
WORDS = {SMALL: "small", MIDDLING: "middling", LARGE: "large", HUGE: "takes both hands"}
SIZES = {SMALL: "knife tinderbox bread heel loaf candle stub spoon whistle dart arrow bolt nail nails needle thread salve cheese egg eggs apple flint whetstone chisel gouge bandage rag cup key letter pencil spindle peg ring button head point tip blade grip guard pommel iron string",
         LARGE: "shaft stave spear bow longbow staff pole blowpipe pike pitchfork javelin stool chair bench axle wheel rake scythe spade shovel plank board post maul ash larch alder sycamore pear",
         HUGE: "ladder yoke table bed baulk log door gate coffin barrel chest trunk"}
SIZE = {x: n for n, words in SIZES.items() for x in words.split()}
LONG = {"spear", "bow", "longbow", "staff", "pole", "blowpipe", "pike", "pitchfork", "javelin", "axe", "scythe", "rake", "spade", "shovel"}  # one of these can be slung on the back
TIMBER = {"larch", "ash", "alder", "sycamore", "pear"}
HEAVY = re.compile(r"\b(iron|steel|stone|lead|clay|water|flour|grain|meal|coal|carcass)\b")
TIMBERS = re.compile(r"\b(oak|larch|ash)\b")  # heavy as a plank or a pole in the rough; a bow or a stick made of it is not
LIGHT = re.compile(r"\b(wool|linen|canvas|straw|wicker|feathers?|hemp|bark|paper|basket)\b")
POCKETS, BELT, SLINGS = 4, 3, 2


def noun(it):
    """The word that says what a thing is: the last, leaving out what it is full of."""
    return (re.findall(r"[a-z]+", re.split(r" of |,|\(", it["name"].lower())[0]) or [""])[-1]


def space(it):
    """How much goes into a thing, or 0 if it is no container."""
    if it["kind"] in ("food", "drink", "material", "remedy", "clothing", "carcass") or " of " in it["name"]:
        return 0
    n = SPACE.get(noun(it), 6 if it["kind"] == "container" else 0)
    words = it["name"].lower().split()
    return math.ceil(n * (2 / 3 if {"small", "little"} & set(words) else 1.5 if {"big", "large", "great"} & set(words) else 1))


def slung(it):
    return bool(space(it)) and noun(it) in SLUNG


def size(it):
    if it["kind"] == "animal" or it["kind"] == "carcass" and "small" in (it["tags"] or ""):  # wild.py: what can be held in one hand
        return MIDDLING
    if it["kind"] == "food" and it["name"].startswith("plucked "):  # a whole bird
        return HUGE if land.TALL.search(it["name"]) else MIDDLING
    if it["kind"] in ("fixture", "carcass"):
        small = re.search(r"hare|rabbit|squirrel", it["name"]) or land.bird(it["name"].removeprefix("dead ")) and not land.TALL.search(it["name"])
        return HUGE if it["kind"] == "fixture" or not small else MIDDLING
    if it["kind"] == "material" and TIMBER & set(json.loads(it["tags"] or "[]")):
        return LARGE
    w = noun(it)
    if w == "yoke" and re.search(r"\b(shoulder|water|milk)\b", it["name"].lower()):  # for one person and two pails, not for oxen
        return LARGE
    if w in SIZE and not (w in TIMBER and it["kind"] != "material"):
        return SIZE[w]
    if space(it):
        return SMALL if space(it) <= 3 else MIDDLING if space(it) <= 24 else HUGE
    return SMALL if it["kind"] in ("food", "drink", "remedy") else MIDDLING


def bulk(it, n=None):
    """The room it takes. Ten small things go in the room of one."""
    n = n or it["qty"]
    return math.ceil(n / 10) if size(it) == SMALL else size(it) * math.ceil(n)


def weight(it):
    from . import water
    full = water.weight(it)
    what = (f"{it['name']} {it['material'] or ''}".lower().replace("water", "") if water.holds(it) else f"{it['name']} {it['material'] or ''}".lower()) + (" carcass" if it["kind"] == "carcass" else "")
    return bulk(it) * (2 if HEAVY.search(what) or it["kind"] == "material" and TIMBERS.search(what) else .5 if LIGHT.search(what) else 1) + full


# ------------------------------------------------------------ what the player has on them
def on(w):
    return w.all("SELECT * FROM items WHERE holder_type='player' AND qty>0 ORDER BY id")


def within(w, iid):
    return w.all("SELECT * FROM items WHERE inside=? AND qty>0 ORDER BY id", iid)


def all_within(w, iid):
    """What is in it, and what is in that, all the way down."""
    out = within(w, iid)
    for i in out:
        out.extend(within(w, i["id"]))
    return out


def seen_into(w, b):
    """Whether the player knows what is in it. Having a thing in hand is not the same as having opened it."""
    return b["id"] in w.get("opened", [])


def shut(w):
    """The ids of the containers the player has not looked into."""
    return {b["id"] for b in w.all("SELECT * FROM items b WHERE EXISTS(SELECT 1 FROM items i WHERE i.inside=b.id AND i.qty>0)") if not seen_into(w, b)}


def left_in(w, box):
    return space(box) - sum(bulk(i) for i in within(w, box["id"]))


def fits(w, it, box, n=None):
    """Whether something would go into a container. Nothing goes into itself, and a long or large thing only into a big one."""
    outer = box
    while outer:
        if outer["id"] == it["id"]:
            return False
        outer = w.one("SELECT * FROM items WHERE id=?", outer["inside"]) if outer["inside"] else None
    if size(it) >= LARGE and space(box) < 40 or size(it) == HUGE:
        return False
    from . import water
    if box.get("litres") or it.get("litres") and water.open_topped(it):  # not into water, and not to be spilt
        return False
    return bulk(it, n) <= left_in(w, box)


def pocket(w):
    return [i for i in on(w) if i["slot"] == "pack" and not i["inside"]]


def room_for(w, it, n=None):
    """Where something small enough could be put away: the id of a container that is carried, 0 for a pocket, None for nowhere."""
    boxes = [b for b in on(w) if space(b) and b["id"] != it["id"]]
    for b in sorted(boxes, key=lambda b: (not slung(b), noun(b) == "quiver" and noun(it) not in ("arrow", "arrows", "dart", "darts", "bolt"), b["id"])):
        if noun(b) == "quiver" and size(it) != SMALL:
            continue
        if fits(w, it, b, n):
            return b["id"]
    from . import water
    if size(it) == SMALL and not (it.get("litres") and water.open_topped(it)) and sum(bulk(i) for i in pocket(w)) + bulk(it, n) <= POCKETS:
        return 0
    return None


def load(w):
    return sum(weight(i) for i in on(w) if not (i["slot"] == "worn" and i["kind"] == "clothing"))


def strength(w):
    return 22 + 3 * w.me["skills"].get("labour", 0)


def burden(w):
    """0 easy, 1 a good deal, 2 heavily laden."""
    x = load(w) / strength(w)
    return 0 if x <= 1 else 1 if x <= 1.7 else 2


def words(w):
    return [["carrying a good deal"], ["heavily laden"]][burden(w) - 1] if burden(w) else []


def too_much(w, it, n=None):
    """Whether it is more than one person can lift on top of the rest."""
    if it["holder_type"] == "player":
        return False
    inner = sum(weight(i) for i in all_within(w, it["id"]))
    return load(w) + weight({**it, "qty": n or it["qty"]}) + inner > 2.6 * strength(w)


SLOWER = (0, .15, .4)
TIRING = (1, 1.25, 1.7)


def settle(w):
    """What is inside a thing goes wherever that thing goes. What was inside a thing that is no more lies where it was."""
    w.x("UPDATE items SET inside=0 WHERE inside>0 AND NOT EXISTS(SELECT 1 FROM items b WHERE b.id=items.inside AND b.qty>0)")
    for _ in range(5):
        if not w.x("""UPDATE items SET holder_type=b.holder_type, holder_id=b.holder_id, slot=CASE WHEN b.holder_type='place' THEN '' ELSE 'pack' END FROM items b
                      WHERE b.id=items.inside AND (items.holder_type<>b.holder_type OR items.holder_id<>b.holder_id OR items.slot<>CASE WHEN b.holder_type='place' THEN '' ELSE 'pack' END)""").rowcount:
            break


def open_up(w, iid):
    """The player has seen what is in it."""
    if iid not in w.get("opened", []):
        w.set("opened", w.get("opened", []) + [iid])


def arrange(w):
    """Sort what the player has on them into real places: bags over the shoulder, small things into them. Nothing is ever lost by it."""
    for b in on(w):
        if slung(b) and b["slot"] in ("pack", "", None) and sum(slung(x) and x["slot"] == "worn" for x in on(w)) < SLINGS:
            w.x("UPDATE items SET slot='worn' WHERE id=?", b["id"])
    for i in pocket(w):
        if noun(i) in LONG and not any(x["slot"] == "back" for x in on(w)):
            w.x("UPDATE items SET slot='back' WHERE id=?", i["id"])
            continue
        box = room_for(w, i)
        if box:
            w.x("UPDATE items SET inside=? WHERE id=?", box, i["id"])
    for b in on(w):
        if space(b):
            open_up(w, b["id"])
    notice(w)


def upgrade(w):
    w.x("ALTER TABLE items ADD COLUMN inside INT DEFAULT 0")
    arrange(w)


# ------------------------------------------------------------ where things were left
def notice(w):
    """What the player can see of their own things, where they are now. What happens to a thing behind their back they do not know until they look for it there."""
    settle(w)
    if w.get("dead"):
        return
    for i in on(w):
        craft.quality(w, i)
    left, here, now = dict(w.get("left", {})), w.here, w.minute
    seen = {str(i["id"]): i for i in w.all("SELECT * FROM items WHERE holder_type='place' AND holder_id=? AND owner='player' AND qty>0 AND hidden=0 AND kind<>'fixture' AND (inside=0 OR inside IN (SELECT value FROM json_each(?)))", here, json.dumps(w.get("opened", [])))}
    for k, r in list(left.items()):
        i = w.one("SELECT * FROM items WHERE id=?", int(k))
        if not i or i["holder_type"] == "player" or (r["place"] == here and i["qty"] <= 0):
            left.pop(k)
        elif r["place"] == here and k not in seen and not r.get("gone"):
            r["gone"] = now
    for k, i in seen.items():
        craft.quality(w, i)
        box = w.one("SELECT name FROM items WHERE id=?", i["inside"]) if i["inside"] else None
        left[k] = dict(name=i["name"], qty=i["qty"], place=here, minute=now, box=box["name"] if box else "")
    w.set("left", left)


# ------------------------------------------------------------ telling it
def many(it):
    return it["name"] if it["qty"] == 1 else f"{it['name']} (x{it['qty']:g})"


def stowed(w):
    """What is put away, by what it is in."""
    out = [f"in the {b['name']}: {', '.join(many(i) for i in within(w, b['id']))}" for b in on(w) if space(b) and seen_into(w, b) and within(w, b["id"])]
    loose = pocket(w)
    return out + ([f"in the pockets: {', '.join(many(i) for i in loose)}"] if loose else [])


def fullness(w, b):
    x = 1 - left_in(w, b) / space(b)
    return "empty" if x <= 0 else "nearly empty" if x < .25 else "part full" if x < .7 else "nearly full" if x < 1 else "full"


def about(w, it):
    who = w.npc(it["owner"]) if it["owner"] not in ("", "player", None) else None
    from .sim import label
    from . import water
    return ", ".join(x for x in (water.says(it), craft.grade(w, it), f"belongs to {label(who)}" if who else "") if x)


def ledger(w):
    """Everything the player has, by where it is, and what they have left elsewhere, as they last saw it."""
    line = lambda i: many(i) + (f": {about(w, i)}" if about(w, i) else "")
    mine, out = on(w), []

    def add(title, sub, rows):
        if rows:
            out.append(dict(title=title, sub=sub, body="", notes=[line(i) for i in rows]))
    add("In hand", "", [i for i in mine if "hand" in i["slot"]])
    add("At the belt", f"{sum(i['slot'] == 'belt' for i in mine)} of {BELT}", [i for i in mine if i["slot"] == "belt"])
    add("On the back", "", [i for i in mine if i["slot"] == "back"])
    add("Worn", "", [i for i in mine if i["slot"] == "worn"])
    for b in mine:
        if space(b) and not seen_into(w, b) and b["id"] in shut(w):
            out.append(dict(title=f"In the {b['name']}", sub="", body="You have not looked in it.", notes=[]))
        elif space(b):
            out.append(dict(title=f"In the {b['name']}", sub=fullness(w, b), body="", notes=[line(i) for i in within(w, b["id"])]))
    add("In the pockets", "", pocket(w))
    out.append(dict(title="The load", sub=(words(w) or ["easily carried"])[0], body=f"Purse: {rules.money(w.me['coin'])}.", notes=[]))
    left = {}
    for r in w.get("left", {}).values():
        p = w.place(r["place"])
        name = r["name"] if r["qty"] == 1 else f"{r['name']} (x{r['qty']:g})"
        left.setdefault(p["name"], []).append(name + (f", in the {r['box']}" if r["box"] else "") + (", but it was gone when you last looked" if r.get("gone") else f", last seen {rules.stamp(w, r['minute'])}"))
    return out + [dict(title=f"Left at {k}", sub="", body="", notes=v) for k, v in sorted(left.items())]
