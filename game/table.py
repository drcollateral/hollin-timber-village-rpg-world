"""The Round Table: it fills in the parts of the world the player has not found, a packet at a time, and writes an encyclopedia as it goes.

At the table: the Surveyor (code) picks a place and what it lacks. The Chronicler writes its people, things and days. The Naturalist writes
beasts, plants, poisons and remedies. The Doubter sees only the draft and looks for faults. The Clerk (code) checks every row, and nothing
that fails goes in. Nothing the player has seen, and nobody in Hollin, is ever changed. Only counts and reason codes are ever printed."""
import asyncio
import hashlib
import json
import math
import os
import re
import sqlite3
import time
import traceback
import zlib
from typing import Literal

import networkx as nx
from pydantic import BaseModel, Field

from . import coins, config, llm as claude, parts, regard, rules, sim, skills, vectors
from .db import World
from .llm import Declined, TurnError, block

J, D = json.loads, json.dumps
NEAR = 960          # minutes of walking from trodden ground
SETTLED = ("hamlet", "town", "village")
TAGS = ("open", "forest", "high", "low", "water", "bog", "road", "dark", "rock")
BANNED = re.compile(r"\bsex(y|ual|ually)\b|\bseduc|\berotic|\bbrothel|\bwhore|\blust(ful|ed)?\b|\bmagic|\bprophe[cs]|\bchosen one|\bdestin(y|ed)|\b(cast|casts|under) a spell|\bspells\b|\benchant|\b(a|the) curse\b|\bcursed\b|\bancient power|\bwizard|\bgoblin|\bel(f|ves)\b|\bokay\b|\"mm\b|\blittle do they know|\bwaiting to be found", re.I)


class Person(BaseModel):
    name: str = Field(description="first name and surname, both plain and unlike any in use")
    age: int
    pronouns: Literal["she/her", "he/him", "they/them"]
    trade: str
    look: str = Field(description="one plain sentence on what a stranger would see")
    epithet: str = Field(description="what a stranger would call them, starting with 'a' or 'an', no name in it")
    persona: str = Field(description="'You ...': three or four sentences on who they are, with one real fault")
    voice: str = Field(description="how they talk, one sentence")
    wants: str = Field(description="what they want this month, small and real")
    private: list[str] = Field(description="two or three things only they know, about their own life")
    bounds: str = Field(description="what they do not know: one sentence")
    morning: str = Field(description="what they are doing in the morning, e.g. 'mending a net by the door'")
    afternoon: str
    evening: str
    can_teach: str = Field(description="one thing they can really make and could show somebody, or empty")
    purse: float = Field(description="in copper, 100 to the silver; a labourer has 100 to 300")
    memories: list[str] = Field(description="two memories, 'You ...'")
    thinks_of: list[str] = Field(description="one entry for each of one or two others here, as 'Their Name: what they think of them'")
    passes_hollin: bool = Field(description="true for at most one person, and only if their work would really take them there now and then")


class Goods(BaseModel):
    name: str
    kind: Literal["food", "drink", "tool", "material", "clothing", "remedy", "part"]
    copper: float = Field(description="the price of one, in copper; 100 copper make a silver, 100 silver a gold")
    seller: str = Field(description="name of one of the people here")
    stock: int


class Thing(BaseModel):
    name: str
    kind: Literal["tool", "material", "fixture", "container", "part"] = Field(description="part: a loose part of something, named for it, such as spear head, axe haft or knife blade")
    material: str
    note: str
    hidden: bool


class Detail(BaseModel):
    text: str = Field(description="what somebody looking closely would see, one plain sentence")
    skill: Literal["woodwork", "timber", "fieldcraft", "labour", "notice", "footing"]
    dc: int = Field(description="8 to 20")


class Happening(BaseModel):
    text: str = Field(description="what a bystander sees, present tense, one or two sentences")
    who: list[str] = Field(description="names of the people it happens to; empty if nobody")
    remembered: str = Field(description="how they remember it, 'You ...'; empty if nobody")
    from_hour: int
    to_hour: int


class Entry(BaseModel):
    title: str = Field(description="the plain name of the thing, place, custom, sickness, beast or plant")
    kind: Literal["place", "custom", "trade", "beast", "plant", "sickness", "history", "weather"]
    text: str = Field(description="two to four plain sentences: what anyone who had met with it could say. No hint of more")
    shown_by: str = Field(description="which happening, detail, thing, person, beast or plant in this packet shows it, by its name or first words")


class PlacePacket(BaseModel):
    people: list[Person]
    goods: list[Goods]
    things: list[Thing]
    details: list[Detail]
    happenings: list[Happening]
    known_here: list[str] = Field(description="four to six things everybody in this place knows about it and its neighbours")
    trouble: str = Field(description="one local trouble with nothing to do with any outsider, as everybody here would put it")
    encyclopedia: list[Entry]


class Beast(BaseModel):
    name: str
    size: int = Field(description="1 hare, 2 fox, 3 deer, 4 boar")
    where: list[Literal[TAGS]]
    wary: int = Field(description="8 easy to come near to 17 hardly ever seen")
    fierce: int = Field(description="0 always runs, 3 attacks when hurt")
    meals: int = Field(description="how many meals of meat; 0 if nobody would eat it")
    skin: str = Field(description="what the skin is called, or empty. Empty for a bird, which gives feathers")
    from_hour: int
    to_hour: int


class Plant(BaseModel):
    name: str = Field(description="a homely country name")
    looks: str = Field(description="how it looks to somebody who does not know it, starting with 'a' or 'some', no name in it")
    where: list[Literal[TAGS]]
    months: list[int] = Field(description="1 to 12 when it can be picked; empty for all year")
    hard_to_find: int = Field(description="8 to 17")
    use: Literal["dressing", "staunch", "clean", "fever", "poison", "food", "none"]
    power: int = Field(description="1 weak, 2 strong, 3 very strong")


class NaturePacket(BaseModel):
    beasts: list[Beast]
    plants: list[Plant]
    known_here: list[str] = Field(description="three to five things country people nearby say about these, one of them wrong")
    encyclopedia: list[Entry]


class Lie(BaseModel):
    """How a new place lies. Added to the packet when the place itself is new."""
    name: str = Field(description="a plain country name for the place, unlike any given, in lower case but for proper names, e.g. 'the long wall' or 'Harrock'")
    description: str = Field(description="what anyone standing there sees, one to three plain sentences, at most 280 characters, no people by name")
    way_there: str = Field(description="how the way to it looks from the nearest place given, to somebody who does not know where it goes; a few words, no names, e.g. 'a walled track going east'")
    way_back: str = Field(description="how the way back looks from this place, in the same manner")


class NewPlacePacket(PlacePacket):
    lie: Lie


class NewNaturePacket(NaturePacket):
    lie: Lie


class Objection(BaseModel):
    approve: bool
    faults: list[str] = Field(description="each fault in one plain sentence; empty if approved")


WORLD = """This is a grounded, pre-industrial country of timber, rough roads and small trades. No magic, no prophecy, no monsters, no chosen people. No sexual content, no flirting and no romance: people may simply be married, or not. Things are heavy, wet, sharp, dear or cheap. People have work to do and most days nothing much happens.

You are adding to a part of it that the player has never seen, so that somebody is already living there when they come. Nobody here is waiting for a stranger. Nobody exists to be useful, to give out errands or to hint at a mystery. There may be things to find, but nobody says so.

Plain words. No similes, no proverbs, no wise one-liners, no modern idiom. Vary people: not everyone is gruff, dry, kind underneath or grieving. Vary the trades, the ages and the troubles."""
CHRONICLER = WORLD + """

You are the Chronicler. Write one packet for the place you are given. People must have dealings with each other, some good, some sour. Each needs a fault that costs them something. The things, the happenings and the trouble should belong to this place and no other. A happening is a small thing that could happen again on another day. Every encyclopedia entry must be shown by something else in the packet; what nothing shows, leave out."""
NATURALIST = WORLD + """

You are the Naturalist. Write beasts and plants for the kind of country you are given, for a game with hunting, wounds, bleeding, fever and poison in it. These are made-up country plants with made-up homely names and made-up effects, given only as a use and a power from 1 to 3. Never name a real poisonous plant, a real poison, or any way of preparing one. Most things growing in a wood are of no use, or of use only for a cut or a pot. Of four plants, one at most is a poison and one at least helps a wound or a fever; let one look a good deal like another that does something else. Beasts are ordinary animals of northern woods and moors that are not in the list already. Every encyclopedia entry is about one of them, tells what a country person could say, and leaves out what only a dangerous mistake would teach."""
DOUBTER = WORLD + """

You are the Doubter. You see a draft and what lies round it, and not why it was written so. Look for: contradiction with what is given; magic or neat coincidence; anything sexual, flirting or romantic; anyone who exists only to be useful, to give out work or to hint; two people who are the same person twice; names too like those in use; stock phrases and picturesque quaintness; anything a stranger could not in fact see that is given as seen; an encyclopedia entry that nothing shows; any explanation of 'the grey' or of anything listed as rumour. Small matters of taste are not faults. Approve what is sound."""


# ------------------------------------------------------------ where packets are kept
class Box:
    """packets.db: written by the table, only read by the game. Packed, so that nobody trips over a spoiler."""

    def __init__(self, path=None):
        path = path or config.WORLD_DB.with_name("packets.db")
        self.con = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.con.execute("CREATE TABLE IF NOT EXISTS packets(id INTEGER PRIMARY KEY, place TEXT, kind TEXT, state TEXT, why TEXT, body BLOB, src TEXT UNIQUE)")
        self.con.execute("CREATE TABLE IF NOT EXISTS pen(one INTEGER PRIMARY KEY CHECK(one=1), who TEXT, until REAL)")
        self.con.execute("CREATE TABLE IF NOT EXISTS advice(id INTEGER PRIMARY KEY, text TEXT)")
        self.con.execute("CREATE TABLE IF NOT EXISTS reviewed(packet INTEGER PRIMARY KEY)")
        self.con.execute("CREATE TABLE IF NOT EXISTS mood(one INTEGER PRIMARY KEY CHECK(one=1), at REAL, text TEXT)")
        if str(path) != ":memory:" and config.PACKETS_FILE.exists():  # packets that come with the game, each taken in once
            for p in J(zlib.decompress(config.PACKETS_FILE.read_bytes())):
                src = hashlib.sha256(D(p, sort_keys=True).encode()).hexdigest()[:16]
                if not self.con.execute("SELECT 1 FROM packets WHERE src=?", (src,)).fetchone():
                    self.add(p["place"], p["kind"], "ready", "", p["body"], src)

    def add(self, place, kind, state, why, body=None, src=None):
        return self.con.execute("INSERT INTO packets(place,kind,state,why,body,src) VALUES(?,?,?,?,?,?)", (place, kind, state, why, zlib.compress(D(body).encode()) if body else None, src)).lastrowid

    def ready(self, but=()):
        """Everything that may go into a world, except the packets that one has already dealt with."""
        ids = [i for i, in self.con.execute("SELECT id FROM packets WHERE state='ready' ORDER BY id") if i not in but]
        for i in ids:
            p, k, b = self.con.execute("SELECT place,kind,body FROM packets WHERE id=?", (i,)).fetchone()
            yield dict(id=i, place=p, kind=k, body=skills.packet(coins.packet(J(zlib.decompress(b)))))

    def take_pen(self, who, seconds=900):
        """Only one table writes at a time, whether from the game or from expand.py."""
        now = time.time()
        return self.con.execute("INSERT INTO pen VALUES(1,?,?) ON CONFLICT(one) DO UPDATE SET who=excluded.who,until=excluded.until WHERE pen.who=excluded.who OR pen.until<?", (who, now + seconds, now)).rowcount == 1

    def drop_pen(self, who):
        self.con.execute("DELETE FROM pen WHERE who=?", (who,))

    # -- for whoever oversees the table
    def advice(self):
        return self.con.execute("SELECT id,text FROM advice ORDER BY id").fetchall()

    def unread(self):
        return [i for i, in self.con.execute("SELECT id FROM packets WHERE state='ready' AND id NOT IN (SELECT packet FROM reviewed) ORDER BY id")]

    def read(self, k):
        r = self.con.execute("SELECT place,kind,state,body FROM packets WHERE id=?", (k,)).fetchone()
        return dict(packet=k, place=r[0], kind=r[1], state=r[2], body=skills.packet(coins.packet(J(zlib.decompress(r[3])))) if r[3] else None) if r else None

    def seen(self, k):
        self.con.execute("INSERT OR IGNORE INTO reviewed VALUES(?)", (k,))

    def say(self, text):
        self.con.execute("INSERT INTO mood VALUES(1,?,?) ON CONFLICT(one) DO UPDATE SET at=excluded.at,text=excluded.text", (time.time(), text))

    def written(self):
        return self.con.execute("SELECT COUNT(*) FROM packets WHERE state='ready'").fetchone()[0]

    def set(self, pid, state):
        self.con.execute("UPDATE packets SET state=? WHERE id=?", (state, pid))

    def counts(self):
        return dict(self.con.execute("SELECT state,COUNT(*) FROM packets GROUP BY state")), dict(self.con.execute("SELECT why,COUNT(*) FROM packets WHERE why<>'' GROUP BY why"))

    def close(self):
        self.con.close()


# ------------------------------------------------------------ the Surveyor
def spoken_of(w, p):
    """What the player has already been told about a place. It must stay true."""
    like = f"%{p['name'].removeprefix('the ')}%"
    return [r["t"] for r in w.all("SELECT text AS t FROM lines WHERE visible=1 AND kind IN ('voice_seen','narration') AND text LIKE ? UNION SELECT body FROM journal WHERE body LIKE ? OR title LIKE ?", like, like, like)][:20]


def pick(w, box):
    """The nearest place still open and still bare, and which seat should write for it. None when all is full."""
    g = nx.Graph()
    for l in w.all("SELECT a,b,minutes FROM links"):
        g.add_edge(l["a"], l["b"], weight=l["minutes"])
    been = [p["id"] for p in w.all("SELECT id FROM places WHERE visited>0") if p["id"] in g]
    far = nx.multi_source_dijkstra_path_length(g, been, weight="weight") if been else {}
    done = {(p, k) for p, k in box.con.execute("SELECT place,kind FROM packets WHERE state='ready' OR (SELECT COUNT(*) FROM packets q WHERE q.place=packets.place AND q.kind=packets.kind)>=3")}
    out = []
    for p in w.all("SELECT * FROM places WHERE known=0 AND visited=0 AND indoor=0"):
        d = far.get(p["id"], 10 ** 6)
        if p["kind"] in SETTLED and (p["id"], "place") not in done:
            out.append((d > NEAR, d, p["id"], "place"))
        elif p["kind"] not in SETTLED + ("road",) and set(J(p["tags"])) & set(TAGS) and (p["id"], "nature") not in done:
            out.append((d > NEAR, d, p["id"], "nature"))
    if not out:
        return None
    natures = box.con.execute("SELECT COUNT(*) FROM packets WHERE kind='nature' AND state='ready'").fetchone()[0]
    places = box.con.execute("SELECT COUNT(*) FROM packets WHERE kind='place' AND state='ready'").fetchone()[0]
    want = "nature" if natures * 3 <= places else "place"  # one packet of beasts and plants to every three of people
    return min(out, key=lambda x: (x[3] != want, *x[:3]))[2:]


def survey(w):
    """Somewhere there was nothing: a new place a few miles from one nobody has found, nearest to trodden ground first, never crowding what is there.
    It is joined only to places nobody has found, so no new way ever opens from anywhere the player has been."""
    r = rules.rng(w, "survey", w.val("SELECT COUNT(*) FROM places"))
    spots = w.all("SELECT id,x,y,known,visited,indoor,kind FROM places")
    ways = {}
    for l in w.all("SELECT a,b FROM links"):
        ways[l["a"]], ways[l["b"]] = ways.get(l["a"], 0) + 1, ways.get(l["b"], 0) + 1
    trod = [s for s in spots if s["visited"]] or spots
    apart = lambda x, y, some: min(math.hypot(x - s["x"], y - s["y"]) for s in some)
    best = None
    for s in sorted((s for s in spots if not s["known"] and not s["visited"] and not s["indoor"] and ways.get(s["id"], 0) < 5), key=lambda s: (apart(s["x"], s["y"], trod), s["id"])):
        for _ in range(12):
            turn, far = r.random() * 2 * math.pi, r.uniform(3, 9)
            x, y = round(s["x"] + far * math.cos(turn), 1), round(s["y"] + far * math.sin(turn), 1)
            if apart(x, y, spots) >= 2.8 and apart(x, y, trod) >= 5:
                score = apart(x, y, trod)
                if best is None or score < best[0]:
                    best = (score, x, y, s)
        if best and apart(s["x"], s["y"], trod) > best[0] + 9:
            break
    if not best:
        return None
    _, x, y, s = best
    settled = r.random() < .6
    land = r.sample(["forest", "high", "low", "water", "rock", "bog", "open"], 2)
    miles = lambda q: math.hypot(x - q["x"], y - q["y"])
    joins = [dict(to=s["id"], minutes=max(20, round(miles(s) * r.uniform(20, 32) / 5) * 5))]
    other = min((q for q in spots if q["id"] != s["id"] and not q["known"] and not q["visited"] and not q["indoor"] and ways.get(q["id"], 0) < 5 and miles(q) <= 10), key=miles, default=None)
    if other and r.random() < .6:
        joins.append(dict(to=other["id"], minutes=max(20, round(miles(other) * r.uniform(20, 32) / 5) * 5)))
    pid = f"np{x:g}_{y:g}".replace("-", "m").replace(".", "p")
    return dict(id=pid, x=x, y=y, kind=("town" if r.random() < .08 else "hamlet") if settled else "woods" if "forest" in land else "country", tags=["open", "road", land[0]] if settled else sorted(set(land)),
                way=r.choice(["track", "path", "cart road", "green way"]), joins=joins)


def brief(w, pid, kind, new=None):
    p = w.place(pid) if not new else dict(name="(you name it)", kind=new["kind"], description="", tags=new["tags"], x=new["x"], y=new["y"])
    if new:
        near = [w.place(j["to"]) for j in new["joins"]]
    else:
        near = _round(w, pid)
    return _brief(w, p, near, pid, kind, new)


def _round(w, pid):
    return w.all("SELECT p.name,p.kind,p.description,p.id FROM links l JOIN places p ON p.id=CASE WHEN l.a=? THEN l.b ELSE l.a END WHERE l.a=? OR l.b=?", pid, pid, pid)


def _brief(w, p, near, pid, kind, new):
    L = [f"[THE PLACE] {p['name']}, a {p['kind']}. {p['description']} Country: {', '.join(p['tags'])}.", "[ROUND IT] " + " ".join(f"{n['name']} ({n['kind']}): {n['description']}" for n in near)]
    folk = w.all("SELECT name,age,trade,persona FROM npcs WHERE home=? OR place=?", pid, pid)
    if folk:
        L.append("[ALREADY LIVING HERE, and not to be changed] " + " ".join(f"{n['name']}, {n['age']}, {n['trade']}. {n['persona']}" for n in folk))
    if new:
        L[0] = f"[A NEW PLACE] Nothing is written here yet. It is a {p['kind']} in country that is {', '.join(p['tags'])}. Name it and say how it lies, in 'lie'. The way to it leaves from {near[0]['name']}."
        L.append("[PLACE NAMES IN USE] " + ", ".join(r["name"] for r in w.all("SELECT name,(x-?)*(x-?)+(y-?)*(y-?) AS d FROM places WHERE indoor=0 ORDER BY d LIMIT 80", p["x"], p["x"], p["y"], p["y"])))
    lately = w.all("SELECT trade,wants FROM npcs WHERE id GLOB 'k[0-9]*' ORDER BY rowid DESC LIMIT 20")
    if lately and kind == "place":
        L.append("[WRITTEN LATELY, so make these people and troubles different] " + "; ".join(f"{n['trade']}, who wants {n['wants']}" for n in lately) + " / " + " ".join(r["text"] for r in w.all("SELECT text FROM area_lore ORDER BY id DESC LIMIT 6")))
    said = [] if new else spoken_of(w, p)
    if said:
        L.append("[ALREADY SAID OF IT, and must stay true]\n" + "\n".join(f"- {s}" for s in said))
    if kind == "place":
        L.append("[NAMES IN USE] " + ", ".join(sorted(names_near(w, p))))
        L.append("[PRICES, for measure, in copper; 100 to the silver, 100 silver to the gold, and there are no other coins] " + "; ".join(f"{r['name']} {r['copper']:g}" for r in w.all("SELECT name,copper FROM prices WHERE seller IN (SELECT id FROM npcs WHERE is_local=1) LIMIT 24")))
        L.append("[RUMOURS, which nobody here explains] " + "; ".join(e["title"] for e in w.all("SELECT title FROM lore WHERE category LIKE '%azard%'")) + "; the grey")
        L.append(f"Write {max(3, 4 - len(folk))} people, 2 or 3 goods, 3 or 4 things (usable timber counts), 2 or 3 details, 3 or 4 happenings, and 3 or 4 encyclopedia entries.")
        if p["kind"] in ("town", "village", "hamlet"):
            L.append("Where people have to walk for their water, say in the description how many minutes, and from what. Whoever sells it can bring about 40 litres on their own back in a day, or 100 with a small beast, so their stock is no more than that comes to.")
    else:
        L.append("[BEASTS THERE ARE ALREADY] " + ", ".join(b["name"] for b in w.all("SELECT name FROM beasts ORDER BY rowid DESC LIMIT 60")))
        L.append("[PLANTS THERE ARE ALREADY] " + ", ".join(b["name"] for b in w.all("SELECT name FROM plants ORDER BY rowid DESC LIMIT 80")))
        L.append("Write 2 beasts, 4 plants, and an encyclopedia entry for each of the more notable ones, 3 to 5 in all.")
    return "\n\n".join(L)


# ------------------------------------------------------------ the Clerk
def names_near(w, p):
    """First names must differ among people who could be met in the same parts. Full names differ everywhere."""
    return [n["name"] for n in w.all("SELECT n.name FROM npcs n LEFT JOIN places p ON p.id=n.home WHERE n.is_local=1 OR n.id NOT GLOB 'k[0-9]*' OR (p.x-?)*(p.x-?)+(p.y-?)*(p.y-?)<=3600", p["x"], p["x"], p["y"], p["y"])]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _texts(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _texts(v)
    elif isinstance(x, list):
        for v in x:
            yield from _texts(v)


def check_people(w, p, d, visitors):
    """What must hold of anybody, and of what they sell and what befalls them, wherever they are."""
    bad, names = set(), {n.split()[0].lower() for n in names_near(w, p)}
    mine = [x["name"].split()[0].lower() for x in d["people"] if x["name"].split()]
    if len(mine) < len(d["people"]):
        bad.add("NAME_TAKEN")
    if len(set(mine)) < len(mine) or set(mine) & names or any(len(m) < 3 or m in COMMON for m in mine):
        bad.add("NAME_TAKEN")
    if any(w.val("SELECT 1 FROM npcs WHERE lower(name)=lower(?)", x["name"]) for x in d["people"]):
        bad.add("NAME_TAKEN")
    if any(not 8 <= x["age"] <= 95 or not 0 <= x["purse"] <= 6000 for x in d["people"]):
        bad.add("PERSON_NUMBERS")
    full = {x["name"].lower() for x in d["people"]}
    if any(g["seller"].lower() not in full or not 5 <= g["copper"] <= 6000 or not 1 <= g["stock"] <= 60 for g in d["goods"]):
        bad.add("GOODS")
    if any(h["who"] and (not {x.lower() for x in h["who"]} <= full or not h["remembered"]) or not 5 <= h["from_hour"] < h["to_hour"] <= 22 for h in d["happenings"]):
        bad.add("HAPPENING")
    if any(not 8 <= x["dc"] <= 20 for x in d["details"]):
        bad.add("DETAIL_DC")
    if sum(x["passes_hollin"] for x in d["people"]) > visitors:
        bad.add("VISITORS")
    if any(n["name"].split()[0].lower() in x["epithet"].lower() for n in d["people"] for x in d["people"]):
        bad.add("NAME_SHOWS")
    return bad


def check(w, pid, kind, d):
    """Reason codes for everything wrong with a packet. Empty means it may go in."""
    if kind not in ("place", "nature"):
        return (makeup if kind == "makeup" else leaders).check(w, pid, d)
    bad = set()
    all_text = " ".join(_texts(d)).lower()
    if BANNED.search(all_text):
        bad.add("WORDING")
    if any(len(t) > 700 for t in _texts(d)):
        bad.add("TOO_LONG")
    p, new = w.place(pid), d.get("new")
    if new:
        joined = [w.place(j["to"]) for j in new["joins"]]
        lie = d["lie"]
        if p or any(not j or j["known"] or j["visited"] for j in joined):
            bad.add("PLACE_CLOSED")
        elif w.val("SELECT 1 FROM places WHERE lower(name)=lower(?)", lie["name"]) or not 3 <= len(lie["name"]) <= 40:
            bad.add("PLACE_NAME")
        if not 20 <= len(lie["description"]) <= 320 or not all(3 <= len(lie[k]) <= 80 and lie["name"].lower().removeprefix("the ") not in lie[k].lower() for k in ("way_there", "way_back")):
            bad.add("PLACE_WORDS")
        p = dict(name=lie["name"], x=new["x"], y=new["y"])
    elif not p or p["known"] or p["visited"]:
        bad.add("PLACE_CLOSED")
    if not p:
        return sorted(bad)
    if len(d["known_here"]) < 3:
        bad.add("TOO_LITTLE")
    if kind == "place":
        have = w.val("SELECT COUNT(*) FROM npcs WHERE home=? OR place=?", pid, pid)
        if len(d["people"]) < max(2, 3 - have) or len(d["things"]) < 3 or len(d["details"]) < 2 or len(d["happenings"]) < 3 or len(d["goods"]) < 1:
            bad.add("TOO_LITTLE")
        bad |= check_people(w, p, d, 1)
        shown = [x["name"] for x in d["people"] + d["things"] + d["goods"]] + [x["text"] for x in d["details"] + d["happenings"]] + [p["name"] if p else ""]
    else:
        if len(d["plants"]) < 3 or len(d["beasts"]) < 1:
            bad.add("TOO_LITTLE")
        old = {r["name"].lower() for t in ("beasts", "plants") for r in w.all(f"SELECT name FROM {t}")}
        new = [x["name"].lower() for x in d["beasts"] + d["plants"]]
        if len(set(new)) < len(new) or set(new) & old:
            bad.add("NAME_TAKEN")
        if any(not 1 <= b["size"] <= 4 or not 8 <= b["wary"] <= 17 or not 0 <= b["fierce"] <= 3 or not 0 <= b["meals"] <= 40 or not b["where"] for b in d["beasts"]):
            bad.add("BEAST_NUMBERS")
        if any(not 1 <= x["power"] <= 3 or not 8 <= x["hard_to_find"] <= 17 or not x["where"] or any(not 1 <= m <= 12 for m in x["months"]) for x in d["plants"]):
            bad.add("PLANT_NUMBERS")
        if sum(x["use"] == "poison" for x in d["plants"]) > 1 or any(x["name"].lower() in x["looks"].lower() for x in d["plants"]):
            bad.add("PLANT_USES")
        if any(r in all_text for r in REAL):
            bad.add("REAL_PLANT")
        shown = [x["name"] for x in d["beasts"] + d["plants"]]
    pool = " ".join(shown).lower()
    if any(not _shares(e["shown_by"], pool) for e in d["encyclopedia"]) or not d["encyclopedia"]:
        bad.add("TRUTH_WITHOUT_SIGN")
    return sorted(bad)


COMMON = {"will", "rose", "mark", "bill", "grace", "hope", "may", "june", "april", "dawn", "joy", "faith", "art", "pat", "rob", "sue", "jack", "frank", "ash", "hazel", "heather", "olive", "ivy", "reed", "clay", "dale", "miles", "grant", "stone", "wood", "carter", "miller", "mason", "drew", "bob", "nick", "rusty", "penny", "sandy", "misty", "autumn", "summer", "win", "gale", "robin", "wren", "martin", "holly", "pearl", "ruby", "daisy", "violet", "iris", "basil", "piers", "chase", "hunter", "ward", "earl", "red", "ray"}
REAL = ("hemlock", "aconit", "wolfsbane", "monkshood", "nightshade", "belladonna", "foxglove", "digitalis", "henbane", "yew berr", "oleander", "ricin", "castor", "curare", "strychn", "arsenic", "death cap", "hellebore", "cyanide")


def _shares(a, pool):
    ws = [x for x in re.findall(r"[a-z]{4,}", a.lower()) if x not in ("happening", "detail", "thing", "person", "beast", "plant", "with", "that", "from", "this")]
    return bool(ws) and sum(x in pool for x in ws) >= max(1, len(ws) // 3)


# ------------------------------------------------------------ one packet
async def sit(w, llm, box, pid, kind, new=None):
    """Write, check, doubt, mend once. Never more than five calls."""
    schema, seat = (NewPlacePacket if new else PlacePacket, CHRONICLER) if kind == "place" else (NewNaturePacket if new else NaturePacket, NATURALIST)
    ranks = kind not in ("place", "nature")
    by = makeup if kind == "makeup" else leaders
    if ranks:
        schema, seat = by.PACKET, by.SEAT
    given, faults, d = by.brief(w, pid, kind) if ranks else brief(w, pid, kind, new), [], None
    notes = box.advice()
    if notes:
        given += "\n\n[STANDING NOTES FROM THE OVERSEER, who has read everything written so far]\n" + "\n".join(f"- {t}" for _, t in notes)
    for _ in range(2):
        ask = given if d is None else f"{given}\n\n[YOUR DRAFT]\n{D({k: v for k, v in d.items() if k not in ("new", "group")})}\n\n[WHAT IS WRONG WITH IT]\n" + "\n".join(f"- {f}" for f in faults) + "\n\nWrite the whole packet again with these mended and the rest kept."
        try:
            d = (await llm.ask(schema, config.NPC_MODEL, [block(seat, True)], [{"role": "user", "content": ask}], effort="medium")).model_dump()
        except Declined:
            return box.add(pid, kind, "dropped", "DECLINED"), "DECLINED"
        if new:
            d["new"] = new
        if ranks:
            d["group"] = kind
        codes = check(w, pid, kind, d)
        if codes:
            faults = [by.WHY.get(c) or WHY.get(c, c) for c in codes]
            why = codes[0]
            continue
        try:
            o = await llm.ask(Objection, config.NPC_MODEL, [block(DOUBTER, True)], [{"role": "user", "content": f"{given}\n\n[THE DRAFT]\n{D(d)}"}], effort="low")
        except Declined:
            return box.add(pid, kind, "dropped", "DECLINED"), "DECLINED"
        if o.approve or not o.faults:
            return box.add(pid, kind, "ready", "", d), ""
        faults, why = o.faults[:8], "DOUBTED"
    if why == "DOUBTED" and not check(w, pid, kind, d) and len(faults) <= 2:
        return box.add(pid, kind, "ready", "", d), ""  # sound in every row, mended once, and only a quibble left
    return box.add(pid, kind, "dropped", why), why


WHY = dict(PLACE_NAME="The place's name is in use already, or too short or long.", PLACE_WORDS="The description must be 20 to 320 characters, and way_there and way_back a few words each without the place's name.", WORDING="A banned word or idea is in it: magic, prophecy, curses, modern idiom.", TOO_LONG="Some piece of text is over 700 characters.", TOO_LITTLE="There is less in it than was asked for.", NAME_TAKEN="A first name or a thing's name is already in use, is used twice, or is an ordinary English word.",
           PERSON_NUMBERS="An age or purse is out of range.", GOODS="Each seller must be one of your people by full name; prices 5 to 6000 copper; stock 1 to 60.", HAPPENING="'who' must be your people by full name, with 'remembered' filled in; hours 5 to 22, the first before the second.",
           DETAIL_DC="Detail difficulties run from 8 to 20.", VISITORS="At most one person passes through Hollin.", NAME_SHOWS="An epithet gives away somebody's name.", TRUTH_WITHOUT_SIGN="An encyclopedia entry has no sign: 'shown_by' must quote the name or first words of something in this packet.",
           BEAST_NUMBERS="A beast's numbers are out of range.", PLANT_NUMBERS="A plant's numbers are out of range.", PLANT_USES="At most one poison, and 'looks' must not contain the plant's name.", REAL_PLANT="A real poisonous plant or poison is named. Make one up.")


def copy_of(w):
    """The table works on a copy of the world, so that a game being played is never held up."""
    c = World(":memory:")
    w.con.backup(c.con)
    return c


async def one(w, llm, box):
    """The next packet. First the places that are bare, nearest first; when there are none, new country."""
    apply_ready(w, box)
    got = pick(w, box)
    if got:
        return await sit(w, llm, box, *got)
    new = survey(w)
    if not new:
        raise TurnError("There is nowhere left to put anything.")
    return await sit(w, llm, box, new["id"], "place" if new["kind"] in SETTLED else "nature", new)


async def always(copy, llm, box, tell, who=None, nap=asyncio.sleep):
    """Write for as long as the program runs. copy: gives a fresh copy of the world. tell: told only whether it is writing or resting."""
    who, fails = who or f"table-{os.getpid()}", 0
    try:
        while True:
            wait, why, w = claude.rest(config.TABLE_KEEP) or 0, "to leave your plan for playing", None
            try:
                if not wait and not box.take_pen(who):
                    wait, why = 60, "expand.py is writing"
                if not wait:
                    await tell("writing")
                    began, w = time.time(), await copy()
                    _, dropped = await one(w, llm, box)
                    fails = fails + 1 if dropped else 0
                    left = claude.rest(config.TABLE_KEEP)
                    if fails >= 3:
                        wait, why = 600, "because the last few came to nothing"
                    elif left is None:  # nothing says how much of the plan is used, so go gently
                        wait, why = 1200, "because Claude Code does not say how much of your plan is left"
                    elif not left:
                        wait = max(1, 5 - (time.time() - began))
                    else:
                        wait = left
            except TurnError:
                wait, why = max(900, claude.rest(config.TABLE_KEEP) or 0), "because Claude is not answering or your plan is used up"
            except Exception as e:  # it must never stop for good without a word; only the place in the code is told, not the words
                at = traceback.extract_tb(e.__traceback__)[-1]
                wait, why = 300, f"after a fault: {type(e).__name__} at {at.filename.replace(os.sep, '/').rsplit('/', 1)[-1]}:{at.lineno}"
            finally:
                if w:
                    w.con.close()
            if wait > 30:
                box.drop_pen(who)
                await tell("resting", wait, why)
            await nap(min(wait, 600))
    finally:
        box.drop_pen(who)


async def expand(w, llm, box, n, say=print):
    """Up to n packets. Prints counts and codes only."""
    made, w, who = 0, copy_of(w), f"expand-{os.getpid()}"
    for _ in range(n):
        if not box.take_pen(who):
            say("the game is writing already; close it first, or let it")
            break
        try:
            i, why = await one(w, llm, box)
        except TurnError as e:
            say(f"stopped: {e}")
            break
        made += not why
        say(f"packet {i}: dropped ({why})" if why else f"packet {i}: ready ({size(box, i)})")
    box.drop_pen(who)
    return made


def size(box, i):
    d = next(p for p in box.ready() if p["id"] == i)["body"]
    return ("a new place, " if d.get("new") else "") + ", ".join(f"{len(d[k])} {k}" for k in ("rooms", "people", "goods", "things", "happenings", "sorts", "caravans", "beasts", "plants", "encyclopedia") if d.get(k))


# ------------------------------------------------------------ into the world
def apply_ready(w, box):
    """Put every ready packet whose place is still undiscovered into the world, once. Each is one whole or nothing."""
    have = {r["packet"] for r in w.all("SELECT DISTINCT packet FROM packet_rows")} | set(w.get("refused", []))
    off = {i for i, in box.con.execute("SELECT id FROM packets WHERE state='off'")}
    for k in sorted(have & off, reverse=True):  # thrown out since: it goes, unless the player has been there
        undo(w, box, k)
    n = 0
    for p in box.ready(have):
        if check(w, p["place"], p["kind"], p["body"]):
            w.set("refused", w.get("refused", []) + [p["id"]])  # the player got there first, or somebody has the name; it may still suit another world
            continue
        w.x("SAVEPOINT packet")
        try:
            if p["body"].get("new"):
                _ground(w, p["id"], p["body"]["new"], p["body"]["lie"])
            dict(place=_place, nature=_nature, makeup=makeup.put).get(p["kind"], leaders.put)(w, p["id"], p["place"], p["body"])
            w.x("RELEASE packet")
            n += 1
        except Exception:
            w.x("ROLLBACK TO packet"); w.x("RELEASE packet")
            box.set(p["id"], "off")  # one bad packet must never keep the game from starting
    return n


def _add(w, k, table, row):
    cols = ",".join(row)
    rid = w.x(f"INSERT INTO {table}({cols}) VALUES({','.join('?' * len(row))})", *row.values()).lastrowid
    w.x("INSERT INTO packet_rows VALUES(?,?,?)", k, table, rid)
    return rid


def _ground(w, k, new, lie):
    """A place that was not there before, and the ways to it."""
    _add(w, k, "places", dict(id=new["id"], name=lie["name"], kind=new["kind"], x=new["x"], y=new["y"], vx=None, vy=None, known=0, visited=0, indoor=0, tags=D(new["tags"]), description=lie["description"], details="[]"))
    for i, j in enumerate(new["joins"]):
        _add(w, k, "links", dict(a=j["to"], b=new["id"], minutes=j["minutes"], kind=new["way"], known=0, hidden_dc=0, label_ab=lie["way_there"] if not i else f"another {new['way']}", label_ba=lie["way_back"] if not i else f"another {new['way']}"))


def _common(w, k, pid, d):
    for t in d["known_here"] + ([d["trouble"]] if d.get("trouble") else []):
        _add(w, k, "area_lore", dict(place_id=pid, text=t))
    for e in d["encyclopedia"]:
        _add(w, k, "encyclopedia", dict(title=e["title"], kind=e["kind"], text=e["text"], place_id=pid, known=0))


def _nature(w, k, pid, d):
    for i, b in enumerate(d["beasts"]):
        _add(w, k, "beasts", dict(id=f"k{k}b{i}", name=b["name"].lower(), size=b["size"], tags=D(b["where"]), wary=b["wary"], fierce=b["fierce"], meat=b["meals"], hide=b["skin"], hours=D([b["from_hour"] % 24, b["to_hour"] % 24]), known=0, area=pid))
    for i, x in enumerate(d["plants"]):
        _add(w, k, "plants", dict(id=f"k{k}p{i}", name=x["name"].lower(), looks=x["looks"], tags=D(x["where"]), months=D(x["months"]), dc=x["hard_to_find"], use=x["use"], power=x["power"], known=0, area=pid))
    _common(w, k, pid, d)


def clean(s):
    return re.sub(r"[;{}\n]", ",", s).strip(" .,")[:120] or "about their own business"


def _place(w, k, pid, d):
    def day(x):
        return f"6 {pid} up and about; 8 {pid} {clean(x['morning'])}; 12 {pid} at a meal; 13 {pid} {clean(x['afternoon'])}; 18 {pid} {clean(x['evening'])}; 22 {pid} asleep"

    ids = put_people(w, k, d, lambda x: pid, day)
    put_things(w, k, d, ids, pid, lambda x: pid)
    old = J(w.val("SELECT details FROM places WHERE id=?", pid))
    w.set("packet_details", {**w.get("packet_details", {}), str(k): old})
    w.x("UPDATE places SET details=? WHERE id=?", D(old + [dict(text=x["text"], skill=x["skill"], dc=x["dc"], lore=None) for x in d["details"]]), pid)
    put_happenings(w, k, d, ids, lambda h: pid)
    _common(w, k, pid, d)


def put_people(w, k, d, home, day):
    """{name: id} of the people of a packet, once they are in the world. home(person): where they live; day(person): how they spend it."""
    ids = {x["name"].lower(): f"k{k}{slug(x['name'].split()[0])}" for x in d["people"]}
    base, skilled = w.get("base", {}), w.get("skilled", {})
    for i, x in enumerate(d["people"]):
        nid = ids[x["name"].lower()]
        at, sched = home(x), day(x)
        visit = [dict(cond=dict(mod=28, days=[(k * 5 + 3) % 28]), sched=f"6 {at} setting out; 11 alehouse resting from the road; 14 yard asking after trade; 16 {at} walking home; 22 {at} asleep")] if x["passes_hollin"] and _visitors(w) < 6 else []
        _add(w, k, "npcs", dict(id=nid, name=x["name"], age=x["age"], pronouns=x["pronouns"], trade=x["trade"], roles="[]", home=at, look=x["look"], epithet=x["epithet"], persona=x["persona"], voice=x["voice"], wants=x["wants"], private=D(x["private"]),
                                bounds=x["bounds"], sched=sched, rest_sched=sched, variants=D(visit), talk=5, is_local=0, coin=x["purse"], known_name=0, knows_player=0, place=at, doing="about their own business"))
        for m in x["memories"]:
            _add(w, k, "memories", dict(npc_id=nid, minute=0, kind="past", text=m))
        for t in x["thinks_of"]:
            other, _, note = t.partition(":")
            if other.strip().lower() in ids and ids[other.strip().lower()] != nid and not w.val("SELECT 1 FROM relations WHERE a=? AND b=?", nid, ids[other.strip().lower()]):
                _add(w, k, "relations", dict(a=nid, b=ids[other.strip().lower()], trust=regard.tie(w, nid, ids[other.strip().lower()], note), debt=0, note=note.strip()))
        if x["can_teach"].strip():
            skilled[nid] = x["can_teach"].strip()
        base.setdefault("coin", {})[nid] = x["purse"]
        if parts.smith(dict(id=nid, age=x["age"], trade=x["trade"], roles="")):
            for g in parts.shelf(dict(id=nid, home=at)):
                _add(w, k, "prices", g)
                base.setdefault("stock", {})[g["id"]] = g["stock"]
    w.set("skilled", skilled)
    w.set("base", base)
    return ids


def put_things(w, k, d, ids, shop, where):
    """What is sold, all in one place, and what lies about, each where it belongs."""
    base = w.get("base", {})
    for i, g in enumerate(d["goods"]):
        tags = {"food": ["food"], "drink": ["drink"], "remedy": ["salve"]}.get(g["kind"], [])
        _add(w, k, "prices", dict(id=f"k{k}g{i}", name=g["name"].lower(), kind=g["kind"], copper=g["copper"], place=shop, seller=ids[g["seller"].lower()], stock=g["stock"], tags=D(tags), known=0, material=""))
        base.setdefault("stock", {})[f"k{k}g{i}"] = g["stock"]
    woods = {t for t in ("ash", "larch", "alder", "sycamore", "pear", "elder", "hazel", "oak", "birch", "yew")}
    for x in d["things"]:
        tags = [t for t in woods if t in (x["material"] + " " + x["name"]).lower()] if x["kind"] == "material" else []
        _add(w, k, "items", dict(name=x["name"].lower(), kind=x["kind"], tags=D(tags), holder_type="place", holder_id=where(x), slot="", owner="", material=x["material"], notes=x["note"], hidden=int(x["hidden"])))
    w.set("base", base)


def put_happenings(w, k, d, ids, where):
    for i, h in enumerate(d["happenings"]):
        spec = dict(id=f"k{k}e{i}", weight=2, place=where(h), text=h["text"], memories={ids[x.lower()]: h["remembered"] for x in h["who"]}, fact=None, hours=[h["from_hour"], h["to_hour"]], effect=None, months=[], day=None, at=None, gap=6, area=where(h))
        _add(w, k, "events", dict(id=spec["id"], spec=D(spec)))


def _visitors(w):
    return sum(n["variants"] != "[]" for n in w.all("SELECT variants FROM npcs WHERE is_local=0 AND id GLOB 'k[0-9]*'"))


def _heard_of(w, row):
    """Whether the player has met this person, or been told of them."""
    n = w.one("SELECT name FROM npcs WHERE rowid=?", row)
    return bool(n and w.val("SELECT 1 FROM lines WHERE visible=1 AND (speaker=? OR text LIKE ?) LIMIT 1", n["name"], f"%{n['name']}%"))


def undo(w, box, k):
    """Take a packet out again, but only while nobody has been there."""
    row = box.con.execute("SELECT place FROM packets WHERE id=?", (k,)).fetchone()
    if not row:
        return "no such packet"
    p = w.place(row[0])
    rows = w.all("SELECT tab,row_id FROM packet_rows WHERE packet=?", k)
    rooms = [w.one("SELECT known,visited FROM places WHERE rowid=?", r["row_id"]) for r in rows if r["tab"] == "places"]
    inner = box.con.execute("SELECT kind FROM packets WHERE id=?", (k,)).fetchone()[0] not in ("place", "nature")
    if rows and (any(_heard_of(w, r["row_id"]) for r in rows if r["tab"] == "npcs") if inner else p["known"] or p["visited"]):
        return "its place has been found, so it stays"
    if inner and any(t.get("packet") == k and t["ranks"] for t in w.get("towns", {}).values()):
        return "its groups have people leading them, so it stays"
    if rooms and not inner:  # whatever was built on from here goes first
        for other in w.all("SELECT DISTINCT r.packet FROM packet_rows r JOIN links l ON r.tab='links' AND l.id=r.row_id WHERE r.packet<>? AND (l.a=? OR l.b=?)", k, p["id"], p["id"]):
            if undo(w, box, other["packet"]) != "off":
                return "a place beyond it has been found, so it stays"
    ids = [w.val("SELECT id FROM npcs WHERE rowid=?", r["row_id"]) for r in rows if r["tab"] == "npcs"]
    for r in rows:
        w.x(f"DELETE FROM {r['tab']} WHERE rowid=?", r["row_id"])
    for n in ids:  # and what they made or came to remember since
        w.x("DELETE FROM items WHERE owner=? AND holder_type='npc' AND holder_id=?", n, n)
        w.x("DELETE FROM memories WHERE npc_id=?", n)
    w.x("DELETE FROM packet_rows WHERE packet=?", k)
    was = w.get("packet_details", {})
    if str(k) in was:
        old = D(was.pop(str(k)))
        w.x("UPDATE places SET details=? WHERE id=?", old, p["id"])
        w.set("packet_details", was)
    w.set("skilled", {n: v for n, v in w.get("skilled", {}).items() if n not in ids})
    if inner:
        crowd.taken_out(w, k, ids)
    box.set(k, "off")
    return "off"


def status(w, box):
    states, why = box.counts()
    open_ = w.val("SELECT COUNT(*) FROM places WHERE known=0 AND visited=0 AND indoor=0")
    full = w.val("SELECT COUNT(DISTINCT place_id) FROM area_lore")
    return [f"places nobody has found: {open_}; written up: {full}", f"packets ready: {states.get('ready', 0)}, dropped: {states.get('dropped', 0)}, switched off: {states.get('off', 0)}", *(f"dropped for {k}: {v}" for k, v in why.items()),
            f"encyclopedia entries: {w.val('SELECT COUNT(*) FROM encyclopedia')}", f"packets nobody has reviewed: {len(box.unread())}, standing notes: {len(box.advice())}",
            *(f"at {time.strftime('%a %H:%M', time.localtime(a))} the table was {t}" for a, t in box.con.execute("SELECT at,text FROM mood")),
            *(f"{k} limit: {used:.0%} used" for k, (used, _) in claude.PLAN.items())]


async def make_ready(w, llm, box):
    """A place for a new character that nobody has been to. Writes one if none is waiting."""
    from .lives import new_place
    apply_ready(w, box)
    rows = new_place(w)
    if rows and w.val("SELECT 1 FROM area_lore WHERE place_id=?", rows[0]["id"]):
        return rows[0]["id"]
    for p in rows[:2]:
        _, why = await sit(w, llm, box, p["id"], "place")
        if not why:
            apply_ready(w, box)
            return p["id"]
    lived = [p["id"] for p in rows if w.val("SELECT COUNT(*) FROM npcs WHERE place=?", p["id"])]
    if lived:
        return lived[0]
    raise TurnError("The round table could not make a new place just now. Try again, or begin somewhere already known.")


from . import crowd, leaders, makeup  # noqa: E402  it builds on what is above
