"""What somebody new may have been before: any trade that is followed where they begin, the ordinary ones its land allows, and six that are followed everywhere.

trades.json is a copy of atlas/book/professions/professions.json, which is where the list is written: 'common' trades with letters for what a place must have
(any one of them; none means anywhere), 'land' with the letters of the places in the encyclopedia, and 'local' with the trades found only in each of those."""
import json
import re
from functools import cache
from pathlib import Path

from . import rules

ROPE, NEEDLE, BILLHOOK = ("fathom of rope", "material", ["rope"], "hemp"), ("needle and thread", "tool", ["sew"], ""), ("billhook", "tool", ["cut", "split"], "ash and iron")
# skills, six points in all, and what they carry. Everyone has a knife, a coat, boots, bread and a tinderbox.
TRADES = {
    "woodworker": (dict(woodwork=2, timber=1, fieldcraft=1, labour=1, notice=1), []),
    "hunter": (dict(fieldcraft=2, shooting=2, notice=1, footing=1), [("hunting bow", "tool", [], "ash"), ("arrow", "tool", [], "ash", 6)]),
    "drover": (dict(labour=2, footing=1, fighting=2, notice=1), [("ash staff", "tool", [], "ash")]),
    "labourer": (dict(labour=3, footing=1, fighting=1, timber=1), [BILLHOOK]),
    "herb gatherer": (dict(healing=2, fieldcraft=2, notice=2), [("pot of salve", "remedy", ["salve"], "")]),
    "pedlar": (dict(notice=2, footing=2, labour=1, healing=1), [NEEDLE, ROPE]),
}
# Any other trade is worked out from its words, the first line that fits: as one of the six, or with skills and a kit of its own.
WORDS = [
    (r"cobbl|shoe|saddl|glove|tann|furrier|leather|parchment", ({"leatherwork": 3, "notice": 1, "labour": 2}, [NEEDLE])),
    (r"tailor|weav|seam|spinn|dyer|lace|quilt|basket|rope|embroid|felt|sail.?mak", ({"needlework": 3, "notice": 2, "labour": 1}, [NEEDLE])),
    (r"\bbone(?!.?sett)|\bhorn.?(work|carv|er)|\bantler|ivory|scrimshaw|comb.?mak", ({"bonework": 3, "notice": 2, "labour": 1}, [])),
    (r"smith|smelt|founder|cutler|farrier|foundry", ({"metalwork": 3, "labour": 2, "notice": 1}, [])),
    (r"mason|stone.?(carv|cut|work)|brick.?(mak|lay)|potter|tiler|kiln|glass|plaster", ({"clay and stone": 3, "labour": 2, "notice": 1}, [])),
    (r"\bcook|bak(er|ing)|brew|distill|cheese|butcher|confection", ({"cooking": 3, "labour": 2, "notice": 1}, [])),
    (r"carpent|joiner|wright|turner|cooper|carver|bowyer|fletcher|woodwork|coffin", "woodworker"),
    (r"herb|heal|midwife|leech|surgeon|forag|apothecar|physician|nurse|mushroom", "herb gatherer"),
    (r"hunt|trapp|fowler|gamekeep|archer|falcon|rat.?catch", "hunter"),
    (r"sawyer|woodcut|fell(er|ing)|logger|charcoal|forester|wood.?ward|raft", (dict(timber=3, labour=2, fieldcraft=1), [BILLHOOK])),
    (r"fish|eel|ferry|boat|sail|oyster|clam|net.?maker|diver|pilot", (dict(footing=2, labour=2, fieldcraft=1, notice=1), [ROPE])),
    (r"drover|carter|shepherd|herd|cattle|muleteer|wagon|teamster|groom|ostler", "drover"),
    (r"guard|watchman|soldier|constable|bailiff|warden|gate.?keep", (dict(fighting=3, notice=2, footing=1), [("ash staff", "tool", [], "ash")])),
    (r"pedlar|peddl|merchant|trader|chandler|shop|grocer|monger|hawker|tinker|broker|factor", "pedlar"),
    (r"clerk|scribe|teach|school|priest|reeve|steward|notary|reckon|toll|innkeep|publican|tavern|alewife|map", (dict(notice=4, footing=1, healing=1), [])),
    (r"quarr|min(er|ing)|dig(ger|ging)|salt|porter|haul|thatch|brick|mill|farm|plough|garden|labour", (dict(labour=4, footing=1, notice=1), [])),
]
PLAIN = (dict(labour=2, notice=2, footing=1, fieldcraft=1), [])
COMMON_PLANT, COMMON_BEAST = 12, 14  # how hard to find a thing may be and still be known to all who live by it

NO_TRADE = re.compile(r"\b(wife|widow(er)?|husband|daughter|son|mother|father|sister|brother|aunt|uncle|cousin|orphan|child|boy|girl|lad|lass|baby|pupil|prisoner|fugitive|stranger|guest|visitor|traveller|nobody|none)\b")
ROAMS = re.compile(r"pedlar|peddl|hawker|tinker|drover|carter|caravan|wagon|teamster|muleteer|sailor|bargee|raft|merchant|scout|messenger|courier|player|minstrel|pilgrim|soldier")
# the letters of the list, for the words the game has for its own country. There is no sea, desert or lasting ice in it yet.
LAND = dict(water="w", forest="t", open="fh", high="h", low="c", bog="m", rock="rk")


@cache
def book():
    return json.loads((Path(__file__).parent / "trades.json").read_text(encoding="utf-8"))


@cache
def listed():
    """Every trade in the list by its name."""
    d = book()
    return {**{j["name"]: j for v in d["local"].values() for j in v}, **{j["name"]: j for j in d["common"]}}


def entry(trade):
    """The trade in the list, or the one these words end in: a river eel catcher is an eel catcher."""
    t = trade.split()
    return next((listed()[" ".join(t[i:])] for i in range(len(t)) if " ".join(t[i:]) in listed()), None)


def like(trade):
    """Which of the six a trade is most like, or ''."""
    if trade in TRADES:
        return trade
    k = next((v for p, v in WORDS if re.search(p, trade)), "")
    return k if isinstance(k, str) else ""


def bring(trade):
    """(skills, kit) of any trade: one of the six, or as the list has it, or worked out from its words."""
    if trade in TRADES:
        return TRADES[trade]
    j = entry(trade)
    if j:
        return j["skills"], [(k["name"], k["kind"], k["tags"], "", k["qty"]) for k in j["kit"]]
    return TRADES[like(trade)] if like(trade) else next((v for p, v in WORDS if re.search(p, trade)), PLAIN)


def names(w):
    """(names nobody new could have heard, whole; surnames, which may well be a trade)"""
    folk = [r["name"].lower().split() for r in w.all("SELECT name FROM npcs")]
    return {f[0] for f in folk} | {r["name"].lower() for r in w.all("SELECT name FROM places")}, {x for f in folk for x in f[1:]}


def plain(trade, known=(frozenset(), frozenset())):
    """The bare trade out of what is written of a person, or '' if it is none, or says whose or who they are."""
    t = re.sub(r"^(a|an|the)\s+", "", (trade or "").strip(), flags=re.I)
    t = re.split(r"[,;:(]|\sof\s(?=(?:the\s)?[A-Z])|\s(?:who|whose|that|with|without|and|or|for|from|at|in|on|near|by|to|turned|now|once)\s", t)[0].strip()
    if "'" in t or "\u2019" in t or any(x.lower() in known[1] and not entry(x.lower()) for x in re.findall(r"(?<=\s)[A-Z]\S+", t)):  # somebody's, or with a name in it
        return ""
    t = re.sub(r"^((retired|former|old|young|poor|lame|blind|travelling|failed|disgraced|sometime|part-time|second|head|chief|only|last)\s+)+", "", t.lower())
    words = t.split()
    if any(" ".join(words[i:j]) in known[0] for i in range(len(words)) for j in range(i + 1, len(words) + 1)):
        return ""
    return t if re.fullmatch(r"[a-z][a-z -]{2,38}", t) and len(words) <= 4 and not NO_TRADE.search(t) else ""


def of_book(what, p):
    """What the list has under this place's own name, however it is written, or None."""
    bare = lambda t: re.sub(r"^the\s+", "", t.strip().lower())
    return next((v for k, v in book()[what].items() if bare(k) == bare(p["name"])), None)


def land(w, where):
    """The letters of the country a place lies in."""
    p = w.place("yard" if where == "hollin" else where)
    if of_book("land", p):
        return set(of_book("land", p))
    tags = {t for x in w.near(4, p["id"]) for t in w.place(x)["tags"]} | set(p["tags"])
    return {c for t in tags for c in LAND.get(t, "")} | ({"p"} if p["kind"] == "town" else set())  # people pass through a town


def own(w, where):
    """The trades of the people who live there, and those found nowhere else."""
    if where == "new":  # nobody knows yet where that is
        return []
    rows = w.all("SELECT trade FROM npcs WHERE age>=16 AND doing<>'dead' AND " + ("is_local=1" if where == "hollin" else "home=?"), *(() if where == "hollin" else (where,)))
    known = names(w)
    found = {plain(r["trade"], known) for r in rows} | {j["name"] for j in of_book("local", w.place("yard" if where == "hollin" else where)) or []}
    return sorted(found - set(TRADES) - {""})


def belongs(w, trade, where):
    """Whether somebody of this trade would have lived there for years: it is found only there, or somebody there follows it and it does not keep them on the road."""
    if trade in {j["name"] for j in of_book("local", w.place("yard" if where == "hollin" else where)) or []}:
        return True
    return trade in own(w, where) and not ROAMS.search(trade)


def known_at_home(w):
    """Once, for a life begun before this was a rule: if everybody in the player's town already knows them, and their trade belongs there, they live there."""
    from . import almanac, names
    near = []
    if w.get("origin") == "road" and w.get("trade") and w.get("life_from") is not None:
        home = almanac.began(w)["id"].replace("yard", "hollin")
        near = names.folk(w, home)
        if len(near) < 5 or not all(w.npc(n)["knows_player"] and w.npc(n)["known_name"] for n in near) or not belongs(w, w.get("trade"), home):
            near = []
    w.set("neighbours", near)
    if near:
        w.set("origin", "settled")


def here(w, where):
    """Every trade somebody new may have had who begins there. It says which trades there are, and never whose."""
    has = set() if where == "new" else land(w, where)
    common = [j["name"] for j in book()["common"] if not j["needs"] or has & set(j["needs"])]
    return list(dict.fromkeys([*TRADES, *own(w, where), *sorted(common)]))


def pick(w, where):
    """One of them by the dice, for a player who would rather be told."""
    return rules.rng(w, "calling", len(w.get("lives", [])), where, w.turn).choice(here(w, where))


def know_country(w, trade, spot):
    """Who lives by plants or by beasts knows the common ones round where they begin."""
    j = None if trade in TRADES else entry(trade)
    what = j["knows"] if j else {"herb gatherer": "plants", "hunter": "beasts"}.get(like(trade), "")
    if what:
        hard, near = ("dc", COMMON_PLANT) if what == "plants" else ("wary", COMMON_BEAST), w.near(30, spot)
        for r in w.all(f"SELECT id,area FROM {what} WHERE area<>'' AND {hard[0]}<=?", hard[1]):
            if r["area"] in near:
                w.x(f"UPDATE {what} SET known=1 WHERE id=?", r["id"])
