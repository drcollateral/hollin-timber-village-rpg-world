"""No two animals are the same size, and no two bones are equally good. How big this one was, and what comes off it."""
import math
import re
from fractions import Fraction

from . import craft, gear, land, rules

HURTS, NEAR = ("upper wing", "lower leg"), 20  # where an old break is, and within how many paces more than size can be seen
SPREAD = .067   # how much longer or shorter than the middle of its kind an animal can be
HEAVIER = .3    # and how much more or less meat it has on it
GRADES = (5, 20, 45, 22, 8)  # crude to fine, out of a hundred, as for anything nobody made
# the upper leg bone of a middling bird of the kind, in inches; and whether it is one of the long-legged ones
LEGS = (("ostrich", 21, 1), ("rhea|emu|cassowary", 15, 1), ("crane", 12, 1), ("flamingo", 11.25, 1), ("stork", 10.5, 1), ("heron|bittern", 8.5, 1), ("spoonbill", 7, 1), ("egret", 6, 1), ("ibis", 6, 1),
        ("stilt|avocet", 5, 1), ("curlew|godwit", 4, 1), ("swan", 8, 0), ("turkey|capercaillie", 8, 0), ("pelican", 6, 0), ("eagle|vulture|condor", 6.5, 0), ("goose|geese", 5.5, 0),
        ("cormorant|gannet|albatross", 4.5, 0), ("owl|hawk|buzzard|kite|harrier|osprey|falcon", 4, 0), ("grouse|pheasant|fowl|hen|cock", 4.2, 0), ("duck|mallard|teal|wigeon|pintail|eider", 3.2, 0))
USUAL = {1: 2.2, 2: 5, 3: 10, 4: 16}        # for a bird of no kind named here
HIND = {1: 4, 2: 6.5, 3: 11.5, 4: 14}       # the lower hind leg bone of a beast, by its size
# each bone: (name, length and width for one of the long-legged, and for any other bird), as a part of the upper leg bone. 0 is small or flat, and not measured
PAIRS = (("upper leg", 1, .0222, 1, .045), ("lower leg", .89, .0222, .6, .045), ("thigh", .29, .0278, .62, .055), ("upper wing", .62, .0333, 1.1, .06), ("thick forewing", .644, .0278, 1.1, .05),
         ("thin forewing", .633, .0167, 1.05, .03), ("wing hand", .29, 0, .6, 0), ("shoulder blade", 0, 0, 0, 0), ("shoulder strut", 0, 0, 0, 0), ("leg splint", 0, 0, 0, 0))
ONES = ("breastbone", "hip and lower back", "wishbone", "skull")
FOUR = (("lower hind leg", 1, .06), ("thigh", .88, .07), ("upper foreleg", .72, .075), ("lower foreleg", .8, .055), ("shoulder blade", .7, 0), ("hip", .75, 0), ("lower jaw", .6, 0))
SNAKES = re.compile(r"\b(\w*snake|viper|adder|python|cobra|boa|asp|serpent|eel|\w*fish|pike|carp|trout|salmon|sturgeon|catfish|lamprey|shark|ray)s?$")
SHELLED = re.compile(r"\b(turtle|tortoise|terrapin)s?$")
BONELESS = re.compile(r"\b(crab|crayfish|lobster|shrimp|prawn|snail|slug|squid|octopus|cuttlefish|jellyfish|leech|worm|beetle|spider|scorpion|mussel|clam|oyster|\w*fly|bee|wasp|ant|locust|cricket)s?$")
SAME = {"hand": "wing hand", "longest neck": "neck", "neck": "neck", "rib": "ribs", "back": "back"}
BILL, FEET, FAT, BONES = {"bill", "beak", "bills", "beaks"}, {"feet", "foot", "claws"}, {"fat"}, {"bone", "bones", "skeleton"}
WHOLE_THING = {"apart", *FAT, *BONES}


# ------------------------------------------------------------ how big this one is
def grown(w, *key):
    """Its size within its kind: -1 the smallest there are, 0 the middle, 1 the biggest."""
    r = rules.rng(w, "its own size", *key)
    return round(sum(r.uniform(-1, 1) for _ in range(2)) / 2, 2)


def born(w, kind, *key, fed=.65, tint=""):
    """All that is settled about one animal from the start: its size, how well it has thriven (-1, 0, 1), and an old hurt if it has one.
    What its bones, hide and feathers are like is drawn from the same key, so it is so already while it is alive. fed: 0 starved, 1 as well fed as can be."""
    key = ":".join(str(x) for x in (kind, *key))
    r = rules.rng(w, "its own body", key)
    fit = r.choices((-1, 0, 1), (max(.02, .9 - fed), .5, max(.02, fed - .4)))[0]
    hurt = f"{r.choice(('left', 'right'))} {r.choice(HURTS)}" if r.random() < .06 else ""
    return dict(born=key, s=grown(w, key), fit=fit, hurt=hurt, **(dict(fed=round(fed, 2), tint=tint) if tint else {}))


def same(k):
    """What goes with an animal from the sighting to the last bone."""
    return {x: k[x] for x in ("s", "born", "fit", "hurt", "fed", "tint") if x in k}


def level(r, rec, n=1):
    """How good some parts of it are. A thriving animal has better ones and a poor one worse, and no two parts are bound to be alike."""
    tilt = .5 * (rec or {}).get("fit", 0)
    return r.choices(range(5), [g * math.exp(tilt * (i - 2)) for i, g in enumerate(GRADES)], k=n)


def plumage(w, rec, *key):
    """How good its feathers are, or its hide."""
    return level(rules.rng(w, *key), rec)[0]


def look(w, b, k):
    """What can be seen of it while it lives. From far off only its size, or that it goes lame; from near by, or in the hand, how it has thriven. A hint of what is in it, and no more."""
    L = [word(k.get("s", 0))]
    if k.get("hurt"):
        L.append("going lame" if "leg" in k["hurt"] else "holding one wing crooked")
        if not land.bird(b["name"], b["hide"]):
            L[-1] = "going lame"
    if colour(k):
        L.append(colour(k))
    if k.get("born") and k.get("paces", 0) <= NEAR:
        t, coat = plumage(w, k, *coat_key(b, k)), "feathers" if land.bird(b["name"], b["hide"]) else "coat"
        L.append(("ragged and patchy in the " + coat, "dull in the " + coat, "", "sleek", "sleek, and very fine in the " + coat)[t])
        L.append({-1: "thin along the back", 1: "well fleshed"}.get(k.get("fit"), ""))
    return ", ".join(x for x in L if x)


def colour(k):
    """Some animals have their colour from what they eat: deep when they are well fed, and washed out when they are not."""
    if not k.get("tint"):
        return ""
    fed = k.get("fed", .5) + .1 * k.get("fit", 0)
    return ("almost white", f"pale, with only a flush of {k['tint']}", k["tint"], f"deep {k['tint']}")[(fed >= .3) + (fed >= .5) + (fed >= .75)]


def coat_key(b, k):
    return ("feathers" if land.bird(b["name"], b["hide"]) else "hide", k["born"])


def own(w, it, rec=None):
    """The size of an animal already in hand. One killed before sizes were known is taken as a middling one."""
    rec = rec or w.get("body", {}).get(str(it["id"])) or {}
    return rec["s"] if "s" in rec else 0 if "killed" in (it["notes"] or "") else grown(w, "item", it["id"])


def word(s):
    return "a big one of its kind" if s >= .5 else "a small one of its kind" if s <= -.5 else ""


def meals(meat, s):
    return max(1, round(meat * (1 + HEAVIER * s)))


def pounds(meat, s):
    """What the meat weighs, to the quarter pound."""
    return inches(max(.25, meat * 1.25 * (1 + HEAVIER * s)), 4)


def inches(x, part=8):
    """10 7/8: as it is read off a rule."""
    n = Fraction(round(x * part), part)
    whole, rest = divmod(n, 1)
    return " ".join(str(v) for v in (int(whole) if whole or not rest else "", rest or "") if v != "")


def long(x, part=8):
    n = inches(x, part)
    return f"{n} of an inch" if " " not in n and "/" in n else f"{n} inch{'' if n == '1' else 'es'}"


def number(text):
    return float(sum(Fraction(x) for x in text.split()))


# ------------------------------------------------------------ the bones
def leg(b):
    """(the measure everything else goes by, whether a bird is one of the long-legged)"""
    if land.bird(b["name"], b["hide"]):
        name = b["name"].lower()
        return next(((n, tall) for x, n, tall in LEGS if re.search(rf"(?:{x})s?\b", name)), (USUAL[b["size"]], 0))
    return HIND[b["size"]], 0


def bones(w, b, s, *key, rec=None):
    """{"L": {bone: [length, width]}, "Q": {bone: {"left": level, "right": level} or [levels]}}, or None for what has none."""
    name = b["name"].lower()
    if BONELESS.search(name):
        return None
    r, (base, tall) = rules.rng(w, "bones", *key), leg(b)
    m, L, Q = base * (1 + SPREAD * s), {}, {}

    def many(n):
        return level(r, rec, n)
    if land.bird(name, b["hide"]):
        for bone, l1, w1, l2, w2 in PAIRS:
            if (l1 if tall else l2):
                L[bone] = [round(m * (l1 if tall else l2), 3), round(m * (w1 if tall else w2), 4)]
            Q[bone] = dict(zip(("left", "right"), many(2)))
        for bone in ONES:
            Q[bone] = many(1)
        necked = re.search(r"swan|flamingo|ostrich|emu|rhea|crane|heron", name)
        Q["neck"], Q["ribs"] = many(19 if necked else 14), many(14)
        L["neck"] = [round(m * .2, 3), 0]
    elif SNAKES.search(name):
        Q.update(skull=many(1), back=many(40 + 20 * b["size"]), ribs=many(30 + 20 * b["size"]))
    else:
        for bone, l1, w1 in FOUR:
            L[bone] = [round(m * l1, 3), round(m * w1, 4)]
            Q[bone] = dict(zip(("left", "right"), many(2)))
        Q["skull"] = many(1)
        if SHELLED.search(name):
            Q["shell"] = many(1)
        else:
            Q["breastbone"], Q["neck"], Q["back"], Q["ribs"] = many(1), many(7), many(19), many(26)
    if rec and rec.get("hurt"):  # it grew together crooked
        side, bone = rec["hurt"].split(" ", 1)
        bone = bone if bone in Q else "lower hind leg"
        if bone in Q:
            Q[bone][side] = 0
    if rec and rec.get("torn"):  # and what did for it broke something
        bone = r.choice([x for x, q in Q.items() if isinstance(q, dict)] or ["ribs"])
        Q[bone] = {**Q[bone], r.choice(("left", "right")): 0} if isinstance(Q[bone], dict) else [0] + Q[bone][1:]
    return dict(of=b["name"], s=s, L=L, Q=Q)


def called(bone, n=1):
    return {"neck": "neck bone", "back": "back bone", "ribs": "rib"}[bone] + "s" * (n > 1) if bone in ("neck", "back", "ribs") else bone


def _size(x):
    return inches(x[0]) + (f" by {inches(x[1], 16)}" if x[1] else "")


def tell(rec, whole=True):
    """All of it in words, as it is written on the thing: what is measured, and how good each one is."""
    L, Q = [], []
    for bone, q in rec["Q"].items():
        n = len(q)
        if not n:
            continue
        if bone in rec["L"]:
            L.append(f"{n} {called(bone, n)}, longest {_size(rec['L'][bone])}" if isinstance(q, list) and n > 1 else f"{n} {called(bone)} {_size(rec['L'][bone])}")
        if isinstance(q, dict):
            Q.append(f"{bone} " + ", ".join(f"{side} {craft.TIERS[t]}" for side, t in q.items()))
        elif bone in ("neck", "back", "ribs"):
            Q.append(f"{called(bone, 2)} " + ", ".join(f"{q.count(t)} {craft.TIERS[t]}" for t in sorted(set(q))))
        else:
            Q.append(f"{bone} {craft.TIERS[q[0]]}")
    return ("every bone of one animal, unbroken" if whole else "what is left of the bones of one animal") + (
        f". Length and width at the middle, in inches: {'; '.join(L)}" if L else "") + f". Quality: {'; '.join(Q)}"


def read(notes, name):
    """The other way about: bones that were written down in words, by hand, before the rules knew of them. Every level and every measure is kept as it was written."""
    m = re.search(r"Quality(?: of its bones)?: (.*)$", notes or "", re.S)
    if not m or not re.search(r"\b(left|right) [a-z]+", m[1]):
        return None
    L, Q, tiers = {}, {}, "|".join(craft.TIERS)
    for part in m[1].strip(" .").split(";"):
        part = part.strip()
        sides = re.findall(rf"\b(left|right) ({tiers})\b", part)
        counts = re.findall(rf"\b(\d+) ({tiers})\b", part)
        if sides:
            Q[_bone(re.split(r" left | right ", part)[0])] = {a: craft.TIERS.index(t) for a, t in sides}
        elif counts:
            Q[_bone(re.split(r" \d", part)[0])] = [craft.TIERS.index(t) for n, t in counts for _ in range(int(n))]
        elif (one := re.fullmatch(rf"(.+) ({tiers})", part)):
            Q[_bone(one[1])] = [craft.TIERS.index(one[2])]
    num = r"\d+(?: \d+/\d+)?|\d+/\d+"
    measured = re.search(r"in inches: (.*?)(?:\. |$)", notes, re.S)
    for bone, a, b in re.findall(rf"(?:\d+ )?([a-z][a-z ,]*?) ({num})(?: by ({num}))?(?=[;,.]|$)", measured[1] if measured else ""):
        L[_bone(bone.split(",")[0])] = [number(a), number(b) if b else 0]
    base = leg(dict(name=name, hide="feathers", size=2))[0]
    s = max(-1, min(1, round((L["upper leg"][0] / base - 1) / SPREAD, 2))) if "upper leg" in L else 0
    return dict(of=name, s=s, L=L, Q=Q)


def _bone(text):
    text = re.sub(r"\bbones?$", "", text.strip()).strip()
    return SAME.get(text, SAME.get(text.rstrip("s"), text))


def set_of(w, it):
    return w.get("bones", {}).get(str(it["id"])) if it else None


def _which(rec, said):
    """(bone, side or '') meant by some words. The first of the likeliest, or None."""
    side = next((x for x in ("left", "right") if x in said), "")
    words = {x.rstrip("s") for x in said} - {"left", "right", "bone", "the", "a", "an", "of", "one", "both", "two", "set", *(x.rstrip("s") for x in gear.words(rec["of"]))}
    score = {b: len(words & {x.rstrip("s") for x in called(b).split()}) for b, q in rec["Q"].items() if q and (not side or not isinstance(q, dict) or side in q)}
    best = max(score.values(), default=0)
    return (next(b for b, n in score.items() if n == best), side) if best else None


def take_out(w, it, said, n, c):
    """One bone, or a few alike, out of a set. Each is a thing of its own from then on. Of a pair, the better one, if they do not say which."""
    from .actions import into_hands, make_item
    rec, words = set_of(w, it), gear.words(said)
    found = _which(rec, words)
    if not found:
        c.fact(f"There is no such bone in the {it['name']}.")
        return
    (bone, side), got = found, []
    for _ in range(max(2 if {"both", "pair"} & set(words) else 1, int(n))):
        q = rec["Q"][bone]
        if not q:
            break
        if isinstance(q, dict):
            at = side or max(q, key=q.get)
            if at not in q:
                break
            t, name = q.pop(at), f"{at} {bone}"
        else:
            t, name = max(q), called(bone)
            q.remove(t)
        name = f"{name if name.split()[-1] in ('bone', 'rib', 'skull', 'breastbone', 'wishbone', 'shell') else name + ' bone'} of {'an' if rec['of'][0] in 'aeiou' else 'a'} {rec['of']}"
        size = rec["L"].get(bone)
        upto = "up to " if bone == "neck" else ""
        note = f"{upto}{long(size[0])} long" + (f", {long(size[1], 16)} across at the middle" if size[1] else "") if size else "small and flat" if bone not in ("skull", "shell") else "whole"
        iid = make_item(w, name, "material", ["bone"], it["holder_type"], it["holder_id"], "", "bone", it["owner"], note)
        w.x("UPDATE items SET inside=? WHERE id=?", it["inside"], iid)
        grade(w, iid, t)
        mine = into_hands(w, w.one("SELECT * FROM items WHERE id=?", iid)) or iid
        got.append((mine, f"the {name}: {note}, {craft.TIERS[t]} quality"))
    if not got:
        c.fact(f"There is no {side + ' ' if side else ''}{bone} bone left in the {it['name']}.")
        return
    left = any(rec["Q"].values())
    w.set("bones", {k: v for k, v in {**w.get("bones", {}), str(it["id"]): rec if left else None}.items() if v})
    w.x("UPDATE items SET notes=?,qty=? WHERE id=?", tell(rec, False), int(left), it["id"])
    c.became[f"i{it['id']}"] = f"i{got[0][0]}"
    c.pass_time(1)
    c.fact("You take out " + "; ".join(x for _, x in got) + ".")


def grade(w, iid, t):
    w.set("graded", {**w.get("graded", {}), str(iid): t})


# ------------------------------------------------------------ what comes off
def _make(w, name, n, material, note, t=None):
    from .actions import make_item
    iid = make_item(w, name, "material", [], "place", w.here, "", material, notes=note)
    w.x("UPDATE items SET qty=? WHERE id=?", n, iid)
    if t is not None:
        grade(w, iid, t)
    return iid


def ends(w, b, s, off, key, want=("bill", "feet"), rec=None):
    """The bill and the feet of a bird, whichever are wanted and still on it. (what came off, in words)"""
    r, m, (_, tall), out = rules.rng(w, "ends", key), leg(b)[0] * (1 + SPREAD * s), leg(b), []
    for part, t in zip(("bill", "feet"), level(r, rec, 2)):
        if part not in want or part in off:
            continue
        if part == "bill":
            _make(w, f"{b['name']} bill", 1, "horn", f"whole, upper and lower halves; {long(m * .4)} along the curve", t)
        else:
            _make(w, f"pair of {b['name']} feet", 1, "skin and bone", f"cut off at the ankle; middle toe {long(m * (.29 if tall else .6))}", t)
        off.append(part)
        out.append(f"the {part}")
    return out


def skeleton(w, b, s, key, rec=None, cooked=False, its=None):
    """The bones as one set. Those written down already are the ones that come out."""
    rec = rec or bones(w, b, s, key, rec=its)
    if not rec:
        return []
    iid = _make(w, f"set of {b['name']} bones", 1, "bone", ("from a cooked animal; " if cooked else "") + tell(rec))
    w.set("bones", {**w.get("bones", {}), str(iid): rec})
    return ["the bones"]


def fat(w, b, s):
    n = {1: 0, 2: 1, 3: 2, 4: 5}[b["size"]] + (s >= .6) - (s <= -.6)
    if b["meat"] < 1 or n < 1 or b["size"] == 1:
        return []
    _make(w, f"lump of {b['name']} fat", n, "fat", "raw, the size of a fist")
    return ["the fat"]


def hide_note(b, s):
    n = {1: 12, 2: 28, 3: 50, 4: 78}[b["size"]] * (1 + SPREAD * s)
    return f"a raw skin, {round(n)} inches long and {round(n * .7)} wide"


def feather_note(b, s):
    base, tall = leg(b)
    return f"the longest {long(base * (1 + SPREAD * s) * (.85 if tall else 1.8), 4)}"


# ------------------------------------------------------------ saves from before
def _written(notes):
    m = re.search(rf"(?:^|; )({'|'.join(craft.TIERS)}) quality$", notes or "")
    return craft.TIERS.index(m[1]) if m else None


def _unread(w):
    known = {**w.get("bones", {}), **w.get("body", {})}
    return [i for i in w.all("SELECT * FROM items WHERE qty>0 AND kind IN ('material','food') AND notes LIKE '%uality%: %'") if str(i["id"]) not in known and read(i["notes"], "")]


def _ungraded(w):
    seen = w.get("graded", {})
    return [i for i in w.all("SELECT * FROM items WHERE qty>0 AND kind='material' AND notes LIKE '% quality'") if str(i["id"]) not in seen and _written(i["notes"]) is not None]


def old(w):
    return bool(_unread(w) or _ungraded(w))


def upgrade(w):
    """Bones and other parts that were written down by hand become ones the rules can read. Nothing is rolled again, and the words on them stay."""
    for i in _unread(w):
        name = re.sub(r"^(set of|plucked|raw|dead) | bones$", "", re.sub(r"^(set of|plucked|raw|dead) ", "", i["name"]))
        rec = read(i["notes"], name)
        if i["kind"] == "material":
            w.set("bones", {**w.get("bones", {}), str(i["id"]): rec})
        else:
            off = [p for p in ("bill", "feet") if re.search(rf"\b{p}\b[^;]*\btaken off", i["notes"])]
            w.set("body", {**w.get("body", {}), str(i["id"]): dict(s=rec["s"], off=off, bones=rec)})
    for i in _ungraded(w):
        grade(w, i["id"], _written(i["notes"]))
