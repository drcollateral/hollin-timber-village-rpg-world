"""What the player's character may look up at any time: what is common knowledge where they come from.

The first character has lived nine years in Hollin and has the almanac the world was made with. Anybody later came in off the road, or has lived for years where they began if their trade belongs there: they get what everybody says
in the place where they began, and people they have not met are told of by their looks, as everywhere else."""
import re

from . import rules
from .db import in_hollin


def began(w):
    """Where the present life began."""
    return w.place(w.val("SELECT place FROM lines WHERE id=(SELECT MIN(id) FROM lines WHERE id>?)", w.get("life_from", 0)) or w.here)


def nameless(w, lines):
    """The lines without the name of anybody the player has not met. A line that cannot be told without one is left out. Names of places stay."""
    folk = w.all("SELECT name,epithet FROM npcs WHERE known_name=0")
    met = {x for r in w.all("SELECT name FROM npcs WHERE known_name=1") for x in r["name"].split()}
    looks = {n["name"].split()[0]: n["epithet"] for n in folk if n["name"].split()[0] not in met} | {n["name"]: n["epithet"] for n in folk}
    kin = {x for n in folk for x in n["name"].split()[1:]} - met
    places = {r["name"] for r in w.all("SELECT name FROM places")}
    either = lambda words: "|".join(re.escape(x) for x in sorted(words, key=len, reverse=True)) or "(?!)"
    spots = rf"(?i:\b(?:{either(places)})\b)"
    names, families = re.compile(rf"(?P<spot>{spots})|\b(?P<who>{either(looks)})\b"), re.compile(rf"(?P<spot>{spots})|\b(?P<who>{either(kin)})(?:s|es)?\b")
    out = []
    for t in lines:
        lost = [m for m in names.finditer(t) if m["who"] and not looks[m["who"]]]
        t = names.sub(lambda m: m["spot"] or looks[m["who"]] or m["who"], t)
        if not lost and not any(m["who"] for m in families.finditer(t)):
            out.append(re.sub(r"^(\W*)([a-z])", lambda m: m[1] + m[2].upper(), t))
    return out


def sections(text):
    """{heading: lines} of the almanac the world was made with."""
    return {p.split("\n", 1)[0].strip(): p.split("\n", 1)[1].strip().split("\n") for p in text.split("\n## ")[1:]}


def read(w):
    book = w.get("almanac")
    if w.get("origin", "hollin") == "hollin":
        return book
    p, me, trade, old = began(w), w.me, w.get("trade", ""), sections(book)
    settled = w.get("origin") == "settled"
    came = "You have lived here for years." if settled else f"You came in off the road on the {rules.stamp(w, w.get('life_start', 0)).rsplit(',', 1)[0]}."
    L = [f"# {p['name'][:1].upper() + p['name'][1:] if not in_hollin(p) else 'Hollin'}, as anybody here knows it", "",
         f"*You are {me['name']}{', ' + ('an ' if trade[:1] in tuple('aeiou') else 'a ') + trade if trade else ''}. {came}*", "", *nameless(w, [p["description"]])]
    if in_hollin(p):
        for h in ("The village", "Timber", "Within a day's walk", "Further off, which is only what people say"):
            L += ["", f"## {h}", "", *nameless(w, [x for x in old.get(h, []) if "Your loft" not in x])]
    else:
        said = nameless(w, [r["text"] for r in w.all("SELECT text FROM area_lore WHERE place_id=? ORDER BY id", p["id"])])
        L += ["", "## What everybody here says", "", *([f"- {t}" for t in said] or ["Nothing out of the ordinary." if settled else "You have not been here long enough to hear."])]
    year = re.search(r"The months are .*?rest day\.", " ".join(old.get("Weather and the year", [])))
    return "\n".join([*L, "", "## Coin", "", "A hundred copper make a silver, and a hundred silver make a gold.", *(["", "## The year", "", year[0].replace("**", "")] if year else [])])
