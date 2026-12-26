"""Worlds and Round Table packets from before the money changed. A penny is 10 copper, 100 copper a silver, 100 silver a gold.

Nothing here runs on a world twice: an old one is known by its prices, which are kept in a column called pence."""
import json
import re

from .rules import money

NUM = dict(a=1, an=1, one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, thirteen=13, fourteen=14, fifteen=15, sixteen=16, seventeen=17, eighteen=18, nineteen=19, twenty=20)
NUM["twenty-seven"] = 27
N = r"(\d+|" + "|".join(sorted(NUM, key=len, reverse=True)) + ")"
WHOLE = [  # passages that a rule could not turn into good sense
    ("Twelve pence to the shilling, five shillings to the crown. A feller earns five pence a day and found, a sawyer six, a shop hand four, a clerk in Tarrant ten. Perhaps nine pounds' worth of coin",
     "A hundred copper to the silver, a hundred silver to the gold. A feller earns 50 copper a day and found, a sawyer 60, a shop hand 40, a clerk in Tarrant a silver. Perhaps two gold's worth of coin"),
    ("Twelve pence a shilling, five shillings a crown. Few here see a crown twice a year.", "A hundred copper a silver, a hundred silver a gold. Few here have ever held a gold piece."),
    ("Twelve pence make a shilling and five shillings make a crown. You have **3s 4d**. A day's work is worth about 4d", "A hundred copper make a silver, and a hundred silver make a gold. You have **4 silver**. A day's work is worth about 40 copper"),
    ("reckoned at four pence, a dozen eggs at two, a goat cheese at three.", "reckoned at 40 copper, a dozen eggs at 20, a goat cheese at 30."),
    ("Ale a penny a quart, a loaf a ha'penny if you bring your own flour, cheese threepence, a sack of flour eighteen pence, an axe head twenty. A day's work is worth fourpence",
     "Ale is 10 copper a quart, a loaf 5 if you bring your own flour, cheese 30, a sack of flour 1 silver 80 copper, an axe head 2 silver. A day's work is worth 40 copper"),
    ("The first ten fall due on the first of Frost. You have six.", "The first 60 silver falls due on the first of Frost. You have 36."),
    ("the size of a crown", "the size of a gold piece"), ("in new pennies", "in new copper"), ("with new pennies", "with new copper"), ("new pennies", "new coppers"), ("1½d", "15c"),
    ("a ha'penny", "5 copper"), ("a halfpenny", "5 copper")]


def _v(x):
    return int(x) if x.isdigit() else NUM[x.lower()]


def text(t):
    """Old sums in a piece of writing, in the new money. Leaves everything else, and anything already changed, as it is."""
    for a, b in WHOLE:
        t = t.replace(a, b)
    sub = lambda pat, f: re.sub(pat, f, t, flags=re.I)
    t = sub(rf"\b{N} crowns?,? (?:and )?{N} shillings?\b", lambda m: money(600 * _v(m[1]) + 120 * _v(m[2])))
    t = sub(rf"\b{N} shillings?,? (?:and )?{N} ?(?:pence|penny)\b", lambda m: money(120 * _v(m[1]) + 10 * _v(m[2])))
    t = sub(rf"\b{N} crowns\b", lambda m: money(600 * _v(m[1])))
    t = sub(rf"\b{N} shillings?\b", lambda m: money(120 * _v(m[1])))
    t = sub(rf"\b{N}[ -]?(?:pence|penny|pennies)\b", lambda m: money(10 * _v(m[1])))
    t = re.sub(r"\bhalf a crown\b", "3 silver", t)
    t = re.sub(r"\bpenny from\b", "ten copper from", t)
    t = re.sub(r"\bpennies\b|\bpence\b", "coppers", t)
    t = re.sub(r"\bhalfpence\b|\bhalfpennies\b", "coppers", re.sub(r"\bhalfpenny\b", "copper", t))
    t = re.sub(r"\bshillings\b", "silvers", t)
    return re.sub(r"(?<=\| )(\d+)d(?= \|)", lambda m: money(10 * int(m[1])).replace(" silver", "s").replace(" copper", "c"), t)


def deep(o):
    return text(o) if isinstance(o, str) else {k: deep(x) for k, x in o.items()} if isinstance(o, dict) else [deep(x) for x in o] if isinstance(o, list) else o


def packet(d):
    """A packet's body in the new money. One with prices in pence is an old one."""
    if not d or not any("pence" in g for g in d.get("goods", [])):
        return d
    d = deep(d)
    d["goods"] = [{**{k: v for k, v in g.items() if k != "pence"}, "copper": round(g["pence"] * 10)} for g in d["goods"]]
    d["people"] = [{**x, "purse": round(x["purse"] * 10)} for x in d["people"]]
    return d


def old(w):
    return any(r["name"] == "pence" for r in w.all("PRAGMA main.table_info(prices)"))


def convert(w):
    """Turn a whole saved world over to the new money."""
    w.x("ALTER TABLE prices RENAME COLUMN pence TO copper")
    w.x("ALTER TABLE offers RENAME COLUMN pence TO copper")
    for t, c in (("prices", "copper"), ("offers", "copper"), ("npcs", "coin"), ("relations", "debt"), ("recipes", "sell")):
        w.x(f"UPDATE {t} SET {c}={c}*10")

    def fix(s):
        if s[:1] in ("{", "[", '"'):
            try:
                o = json.loads(s)
            except ValueError:
                return text(s)
            n = deep(o)
            return s if n == o else json.dumps(n)
        return text(s)
    for t in [r["name"] for r in w.all("SELECT name FROM main.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite%'")]:
        for r in w.all(f"SELECT rowid AS _r,* FROM main.{t}"):
            for c, v in r.items():
                if c != "_r" and isinstance(v, str) and v:
                    n = fix(v)
                    if n != v:
                        w.x(f"UPDATE main.{t} SET {c}=? WHERE rowid=?", n, r["_r"])
    w.x("UPDATE lore SET keywords=replace(replace(replace(keywords,'\"penny\"','\"copper\"'),'\"shilling\"','\"silver\"'),'\"crown\"','\"gold\"') WHERE entry_id='E1'")
    me = w.me
    me["coin"] = round(me["coin"] * 10)
    w.set("player", me)
    w.set("wages_due", w.get("wages_due", 0) * 10)
    base = w.get("base")
    if base:
        base["coin"] = {k: v * 10 for k, v in base.get("coin", {}).items()}
        w.set("base", base)
    # quality went from seven levels to nine: masterwork was 5 and perfect 6
    w.set("worth", {i: {**m, "plain": m["plain"] * 10, "tier": m["tier"] + (2 if m["tier"] > 4 else 0)} for i, m in w.get("worth", {}).items()})
    w.set("orders", [{**{k: v for k, v in o.items() if k != "pence"}, "copper": o["pence"] * 10} for o in w.get("orders", [])])
    w.set("for_sale", None)
