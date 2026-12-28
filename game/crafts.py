"""The making skills. What a thing is made of decides which of them makes it, and handiness lies under them all."""
import json
import re

from . import gear, rules

ALL = ("woodwork", "bonework", "leatherwork", "needlework", "clay and stone", "metalwork", "cooking")
OVER, SHARE, STEP = "handiness", 10, 2  # what all making feeds: a tenth of the practice, and +1 to any making for every two levels
STUFF = {
    "woodwork": {*gear.WOODS, "wood", "wooden", "timber", "plank", "board", "stave", "billet", "log", "bark", "bamboo", "cane", "cork", "apple", "cherry", "walnut", "lime", "willow", "box", "maple", "elm", "beech", "pine", "fir", "spruce", "holly"},
    "bonework": {"bone", "horn", "antler", "shell", "bill", "beak", "ivory", "tusk", "tooth", "teeth", "claw", "hoof", "quill"},
    "leatherwork": {"leather", "hide", "skin", "rawhide", "gut", "sinew", "fur", "pelt", "bladder", "parchment", "suede"},
    "needlework": {"cloth", "wool", "linen", "canvas", "cotton", "silk", "felt", "hemp", "flax", "yarn", "thread", "string", "cord", "twine", "rope", "wicker", "withy", "withie", "straw", "rush", "rushe", "reed", "grass", "raffia", "blanket", "ribbon", "lace"},
    "clay and stone": {"clay", "stone", "flint", "slate", "brick", "marble", "chalk", "plaster", "limestone", "sandstone", "granite", "soapstone", "earthenware", "obsidian", "glass", "tile"},
    "metalwork": {"iron", "steel", "metal", "copper", "brass", "bronze", "tin", "lead", "silver", "gold", "pewter", "wire"},
    "cooking": {"fat", "tallow", "lard", "suet", "butter", "oil", "flour", "meal", "grain", "oat", "barley", "wheat", "rye", "bean", "pea", "meat", "fish", "egg", "milk", "cheese", "honey", "beeswax", "herb", "berry", "berrie", "fruit", "root",
                "onion", "mushroom", "salt", "yeast", "malt", "nut", "vegetable", "turnip", "cabbage", "water", "food", "bread"},
}
# what these are called settles it, whatever goes into them
CALLED = {
    "needlework": {"basket", "creel", "hamper", "net", "rope", "cord", "string", "twine", "thread", "yarn", "mat", "hammock", "bowstring", "cloth", "wicker"},
    "cooking": {"salve", "ointment", "balm", "stew", "soup", "broth", "pottage", "porridge", "gruel", "bread", "loaf", "bannock", "pie", "pasty", "cake", "pudding", "dumpling", "sausage", "cheese", "butter", "jam", "pickle", "ale", "beer", "tea", "candle", "soap", "sauce", "dripping"},
}
BINDS = {"thread", "cord", "twine", "string", "rope", "glue", "nail", "wire", "rivet", "sinew", "gut", "pitch", "wax", "beeswax", "resin", "oil", "water", "needle", "pin", "peg", "paint", "dye", "feather"}  # used on a thing, and no work of their own
METAL_PARTS = {"blade", "blades", "guard", "pommel", "iron"}
WORD = {"woodwork": "wood", "bonework": "bone", "leatherwork": "leather", "needlework": "cloth", "clay and stone": "clay or stone", "metalwork": "metal", "cooking": "food"}
CUTS = {"woodwork", "bonework", "leatherwork"}  # the work that takes the edge off a knife
TRADE = dict(smith="metalwork", woodwright="woodwork", basketmaker="needlework", weaver="needlework")  # craft.CRAFTS, the villagers' own
NOT_EATEN = {"salve", "ointment", "balm", "candle", "soap"}


def word(x):
    """The craft that one word of stuff belongs to, or ''."""
    ws = gear.words(x)
    return next((c for w in reversed(ws) for c, stuff in STUFF.items() if w in stuff), "")


def of(name, stuff, said=""):
    """(the skill that makes a thing, the others that have a part in it). stuff: {material: how much}, or a list of words. said: what the judge took it for, if nothing else tells."""
    amounts = stuff if isinstance(stuff, dict) else {x: 1 for x in stuff}
    last = (gear.words(re.split(r" of | for |,|\(", name)[0]) or [""])[-1]
    main, by = next((c for c, names in CALLED.items() if last in names), ""), {}
    for x, n in amounts.items():
        c = word(x)
        if c and not (set(gear.words(x)) & BINDS):
            by[c] = max(by.get(c, 0), n)
    if main:
        return main, []
    main = max(by, key=by.get) if by else next((c for c in map(word, amounts) if c), "") or (said if said in ALL else "") or word(name) or "woodwork"
    return main, [c for c in by if c != main and main != "cooking" and c != "cooking"]


def of_rec(w, rec, material=""):
    """The same for a way of making something."""
    stuff = json.loads(rec["materials"] or "{}")
    if material and material not in stuff and not stuff:
        stuff = {material: 1}
    return of(rec["output"] or rec["name"], stuff, w.get("crafts", {}).get(rec["id"], ""))


def main_stuff(rec, material, skill):
    """The one word for what the most of it is made of, or ''."""
    return next((w for x in (*json.loads(rec["materials"] or "{}"), material or "") for w in gear.words(x) if w in STUFF[skill]), "")


def by_part(names, main, others):
    """Which craft makes each part of a thing. What a part is called may say; if not, the later parts are taken for the lesser materials."""
    out = {p: of_part(p, main, others) for p in names}
    left = [x for x in others if x not in out.values()]
    free = [p for p in names[1:] if p != "fitting" and not word(p) and out[p] == main]
    for x, p in zip(reversed(left), reversed(free)):
        out[p] = x
    return out


def of_part(part, main, others):
    """Which of a thing's crafts makes one part of it."""
    c = word(part)
    if c in others or c == main:
        return c
    return "metalwork" if part in METAL_PARTS and "metalwork" in others else main


def of_item(it):
    """What a thing already made is made of."""
    return of(it["name"], gear.words(it["material"] or "") or json.loads(it["tags"] or "[]") or [])[0]


def helps(w, skill):
    """What having made things all their life does for somebody, at any making at all."""
    return w.me["skills"].get(OVER, 0) // STEP if skill in ALL else 0


def beside(w, skill):
    """Whether somebody who has mastered this very craft is by."""
    from . import craft
    return any((level_of(w, n, skill) or 0) >= craft.MASTER for n in w.present())


def level_of(w, n, skill):
    """How good somebody is at one skill, if it is what they live by or the thing they are known for; otherwise None."""
    from . import callings, craft
    if skill == "woodwork" and n["id"] == "odrun":
        return craft.TOP
    m = craft.maker(w, n)
    if m and TRADE.get(m[0]) == skill:
        return m[1]
    thing, knows = w.get("skilled", {}).get(n["id"], ""), callings.bring((n["trade"] or "").lower())[0]
    if skill in ALL and thing and of(thing, [])[0] == skill or n["age"] >= 16 and knows is not callings.PLAIN[0] and knows.get(skill, 0) >= 2:
        return m[1] if m else craft._level(w, n, "their own")
    return None


def forge(w):
    """Metal is worked where there is a forge or an anvil, and nowhere else."""
    return any(re.search(r"\b(forge|anvil|smithy)\b", i["name"].lower()) for i in w.all("SELECT name FROM items WHERE holder_type='place' AND holder_id=? AND kind='fixture' AND qty>0", w.here))


def hours_in(me):
    """All the practice that has ever gone into making things."""
    from . import craft
    return sum(sum(craft.NEED[:me["skills"].get(s, 0)]) + me.get("practice", {}).get(s, 0) for s in ALL)


# ------------------------------------------------------------ saves from before
def old(w):
    return OVER not in w.me["skills"]


def upgrade(w):
    """Woodwork stays as it is. The new skills begin at nothing, unless the trade they have always followed is one of them; handiness begins with a tenth of all they have made."""
    from . import callings, craft
    me = w.me
    knows = callings.bring(w.get("trade"))[0] if w.get("trade") else {}
    for s in ALL:
        me["skills"].setdefault(s, knows.get(s, 0))
    level, left = 0, hours_in(me) / SHARE
    while level < craft.TOP and left >= craft.NEED[level]:
        left -= craft.NEED[level]
        level += 1
    me["skills"][OVER] = level
    me.setdefault("practice", {})[OVER] = round(left, 3)
    w.set("player", me)
