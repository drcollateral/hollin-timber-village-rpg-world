"""When the player's character dies, that is the end of them. Their life is written down, the world goes on, and somebody new walks into it.

What the old character learned dies with them; what they did does not. People remember, things lie where they fell, and there is a grave."""
import json
import re

from . import callings, carry, config, craft, crafts, gear, life, harm, names, parts, rules, sim, social, vectors, wild
from .callings import TRADES
from .db import in_hollin
from .llm import Declined, TurnError, block

SKILLS = (*crafts.ALL, "timber", "fieldcraft", "labour", "notice", "footing", "fighting", "shooting", "healing", crafts.OVER)
SIMPLE = ("spoon", "whistle", "stick", "mallet", "handle")
# what somebody who does not know Hollin would call the people in it, from their looks alone
STRANGERS = dict(
    anselm="a tall thin man with a stoop", berta="a woman with heavy forearms and pinned sleeves", colm="an old man with a stiff leg and great eyebrows", corin="a wiry man in a clean shirt",
    dunstan="a thick-necked man with sawdust in his eyebrows", edda="a straight-backed woman with a pencil behind her ear", gregor="a white-haired man black with soot", hetty="a stout floury woman",
    hew="a huge man with a singed beard", isa="a thin-faced woman with a grey streak", joss="a lean young man in a good coat", lorne="a weather-red woman in a greasy leather hat",
    marl="a crop-haired woman with a patched sleeve", nan="a narrow woman in mended spectacles", odrun="a broad man with a square grey beard", peg="a small bent old woman with a stick",
    pip="a small girl in an old cap", rafe="a tall man in a well-brushed black coat", sib="a short freckled woman with a nicked ear", tam="a lanky boy with a cut thumb", wil="a sooty boy with scabbed knees")

EPITAPH = """You write the short account of a life at the end of a grounded text roleplay. The character has died and will not come back.

- Use only what you are given: these are things the player saw, said and did. Invent nothing: no feelings, no last words, no meaning they did not have. If little happened, write little.
- Past tense, third person, by name. 120 to 220 words in two or three short paragraphs. Plain and exact, warm without sentiment. No moral, no lesson, no comparison, no prophecy.
- Tell how they lived, what they made or tried to make, whom they dealt with, one or two small particular moments worth keeping, what was left unfinished, and how they died.
- The counts and the notebook are only for you to work from: use at most one or two of them, where they matter, and never mention that there is a record, a count or a notebook.
- Never hint at anything the character did not find out, and never say that there was something to find out."""


def past(w):
    return w.get("lives", [])


def since(w):
    """The first line of the present life. Nothing before it belongs to the present character."""
    return w.get("life_from", 0)


def stats(w):
    me, made = w.me, w.get("made", {})
    best = max((v["tier"] for i, v in w.get("worth", {}).items() if (w.val("SELECT notes FROM items WHERE id=?", int(i)) or "").endswith(f"by {me['name']}")), default=None)
    top = max(((k, v) for k, v in me["skills"].items() if k != crafts.OVER), key=lambda kv: kv[1])
    days = rules.day(w.minute) - w.get("life_day", 0) + 1
    out = [f"{days} day{'s' if days != 1 else ''}"]
    if made:
        out.append(f"made {sum(made.values())} thing{'s' if sum(made.values()) != 1 else ''}" + (f", the best of them {craft.TIERS[best]}" if best is not None else ""))
    out.append(f"best at {top[0]} ({craft.word(top[1])})")
    out.append(f"knew {w.val('SELECT COUNT(*) FROM npcs WHERE known_name=1')} people by name")
    out.append(f"had been to {w.val('SELECT COUNT(*) FROM places WHERE known=1 AND visited>0')} places")
    return out


async def end(w, llm, emit=None):
    """Write the life down and bury the character. Runs once, in the turn they die."""
    me, n = w.me, len(past(w)) + 1
    facts = stats(w)
    notes = [f"- {r['title']}: {r['body']}" for r in w.all("SELECT title,body FROM journal WHERE tab NOT LIKE '%@%' ORDER BY id")]
    seen = [(f"{r['speaker']}: " if r["speaker"] else "") + r["text"] for r in w.all("SELECT speaker,text FROM lines WHERE visible=1 AND id>? AND kind<>'roll' ORDER BY id", since(w))]
    story = "\n".join(seen)
    if len(story) > 60000:  # the beginning, the end, and a spread of what came between
        step = max(1, len(seen) // 160)
        story = story[:10000] + "\n...\n" + "\n".join(seen[::step])[:20000] + "\n...\n" + story[-30000:]
    ask = "\n".join([f"{me['name']} ({me['pronouns']}). Began {rules.stamp(w, w.get('life_start', 390))}, died {rules.stamp(w, w.minute)}. {w.get('dead')}",
                     f"Before this: {'nine years living in the loft over the woodshop in Hollin, and working there' if w.get('origin', 'hollin') == 'hollin' else ('an ' if w.get('trade', '')[:1] in tuple('aeiou') else 'a ') + w.get('trade', '') + ' from somewhere else, who came to ' + w.place(w.val('SELECT place FROM lines WHERE id=(SELECT MIN(id) FROM lines WHERE id>?)', since(w)))['name'] + ' by the road'}.", "[PLAIN COUNTS]", *facts, "[THE NOTEBOOK]", *notes[-300:], "[WHAT THE PLAYER SAW, IN ORDER]", story, "", "Write the account."])
    text = ""
    if emit:
        await emit("epitaph_start", name=me["name"])
    try:
        async for t in llm.speak(config.NARRATOR_MODEL, [block(EPITAPH, True)], [{"role": "user", "content": ask}], effort="medium"):
            text += t
            if emit:
                await emit("delta", text=t)
    except (Declined, TurnError):
        text = ""
    if not text.strip():
        text = f"Of {me['name']} there are {facts[0]} to tell of. {w.get('dead')}"
        if emit:
            await emit("replace", text=text)
    if emit:
        await emit("end")
    w.set("lives", past(w) + [dict(n=n, name=me["name"], pronouns=me["pronouns"], died=rules.stamp(w, w.minute), how=w.get("dead"), place=w.here, turn=w.turn, account=text.strip(), stats=facts, origin=w.get("origin", "hollin"), neighbours=w.get("neighbours", []))])
    _bury(w, n)


def _bury(w, n):
    me, here = w.me, w.place(w.here)
    near = [x["id"] for x in w.present()]
    known = bool(near) or in_hollin(here)
    w.x("UPDATE items SET holder_type='place',holder_id=?,slot='',owner='',inside=0 WHERE holder_type='player'", w.here)
    w.x("UPDATE items SET owner='' WHERE owner='player'")
    w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes) VALUES(?,'fixture','[]','place',?,'','','',?)",
        f"grave of {me['name']}" if known else f"bones of {me['name']}", _ground(w), f"{me['name']}, died {rules.stamp(w, w.minute).rsplit(',', 1)[0]}")
    locals_ = [x["id"] for x in w.all("SELECT id FROM npcs WHERE is_local=1 AND doing<>'dead'")]
    told = near + (locals_ if known and in_hollin(here) else [])
    social.add_fact(w, f"{me['name']} is dead. {w.get('dead')}" if known else f"{me['name']} went out and has not come back.", 0, sorted(set(told if known else locals_)))
    for x in near:
        vectors.remember(w, x, f"You were there when {me['name']} died.", "event")
    for p in w.all("SELECT * FROM projects WHERE status='open'"):
        w.x("UPDATE projects SET status='left' WHERE id=?", p["id"])
    w.x("UPDATE relations SET b=? WHERE b='player'", f"past{n}")
    w.x("UPDATE journal SET tab=tab||? WHERE tab NOT LIKE '%@%'", f"@{n}")
    w.x("UPDATE offers SET open=0")


def _ground(w):
    p = w.place(w.here)
    if not p["indoor"]:
        return p["id"]
    return w.val("SELECT p.id FROM links l JOIN places p ON p.id=CASE WHEN l.a=? THEN l.b ELSE l.a END WHERE (l.a=? OR l.b=?) AND p.indoor=0 ORDER BY l.minutes LIMIT 1", p["id"], p["id"], p["id"]) or p["id"]


# ------------------------------------------------------------ somebody new
def starts(w):
    """Where a new character may begin: places people live that an earlier one walked in, by the names the player knows."""
    out = [dict(id="hollin", name="Hollin")] if w.val("SELECT 1 FROM places WHERE id='yard' AND visited>0") else []
    out += [dict(id=p["id"], name=p["name"]) for p in w.all("SELECT id,name FROM places WHERE visited>0 AND (kind IN ('hamlet','town') OR (kind='village' AND abs(x)+abs(y)>1)) AND indoor=0 ORDER BY visited DESC") if p["name"].lower() != "hollin"]
    return out + [dict(id="new", name="somewhere nobody has been")]


def parse(w, text):
    """A new character from plain words, for playing without the form: 'Maren, she/her, hunter, somewhere new'."""
    low = text.lower()
    who = next((p for p in ("she/her", "he/him", "they/them") if p in low), "")
    where = next((s["id"] for s in starts(w) if s["name"].lower() in low), "new" if re.search(r"\bnew\b|nobody has been|unknown", low) else "")
    name = re.split(r"[,.;\n]", text.strip())[0].strip()
    rest = low[len(name):]
    trade = max((t for t in callings.here(w, where) if re.search(rf"\b{re.escape(t)}\b", rest)), key=len, default="") if where else ""
    trade = trade or ("any" if re.search(r"\b(pick for me|you (choose|pick)|any(thing| trade)?)\b", rest) else "")
    return dict(name=name, pronouns=who, trade=trade, where=where) if name and trade and who and where and len(name) <= 30 else None


def how_to(w, text=""):
    where = next((s for s in starts(w) if s["name"].lower() in text.lower()), None)
    return ("To begin again, write a name, pronouns, what they were, and where, with commas between. For example: Maren, she/her, hunter, somewhere new. They may be: " + ", ".join(TRADES)
            + ", or any other trade that is followed where they begin, or 'pick for me'. They may begin in: " + ", ".join(s["name"] for s in starts(w)) + "."
            + (f" In {where['name']} they may be: {', '.join(callings.here(w, where['id']))}." if where else " Write only the name of a place to see every trade there."))


def begin(w, name, pronouns, trade, where):
    """where: the id of a place, already checked and, if new, already made ready."""
    name = "".join(ch for ch in name if ch.isalpha() or ch in " -'").strip()[:30]
    if trade == "any":
        trade = callings.pick(w, where)
    if not name or trade not in callings.here(w, where):
        raise TurnError(how_to(w))
    if name.lower() in {x["name"].lower() for x in past(w)} | {r["name"].lower() for r in w.all("SELECT name FROM npcs")} | {r["name"].split()[0].lower() for r in w.all("SELECT name FROM npcs WHERE known_name=1")}:
        raise TurnError("Somebody already has that name. Choose another.")
    from .actions import make_item
    spot = "yard" if where == "hollin" else where
    skills, kit = callings.bring(trade)
    settled = callings.belongs(w, trade, where)  # who follows a trade of the place has lived there for years; anybody else comes along the road
    folk = names.folk(w, where) if settled else []
    # the world goes on for three days before anybody new comes along the road
    w.set("dead", None)
    w.set("place", spot)
    w.set("asleep", True)
    sim.jump(w, 3 * 1440 + (1440 + 9 * 60 - rules.tod(w.minute)) % 1440)
    w.set("asleep", False)
    w.set("player", dict(name=name, pronouns=pronouns, coin=300, hunger=30, thirst=15, fatigue=15, cold=0, exposure=0, stage=-1, fog_mod=0, skills={**{k: 0 for k in SKILLS if k != crafts.OVER}, **skills}))
    crafts.upgrade(w)
    w.set("trade", trade); w.set("origin", "settled" if settled else "road"); w.set("neighbours", folk); w.set("life_day", rules.day(w.minute)); w.set("life_start", w.minute)
    w.set("life_from", w.val("SELECT COALESCE(MAX(id),0) FROM lines"))
    for k, v in dict(details_seen=[], looked=[], learning={}, lessons={}, made={}, tried={}, pieces={}, fitted={}, edge=40, for_sale=None, wages_due=0, quarry=None, trail=None, sign=None, shop_hand=False, orders=[], jobs=[], warmed={}, owed={}, favours=[], outcomes=[], did=[], borrowed={}, promised={}, awaiting={}, paid=None, missing=[], coin_left=[], feats=[]).items():
        w.set(k, v)
    w.x("UPDATE npcs SET known_name=0, knows_player=0")
    for nid in folk:
        w.x("UPDATE npcs SET known_name=1, knows_player=1 WHERE id=?", nid)
    w.x("UPDATE places SET known=0"); w.x("UPDATE links SET known=0"); w.x("UPDATE prices SET known=0"); w.x("UPDATE lore SET discovered_by_player=0"); w.x("UPDATE encyclopedia SET known=0"); w.x("UPDATE recipes SET known=0")
    w.x("UPDATE beasts SET known=(area='')"); w.x("UPDATE plants SET known=(area='')")
    callings.know_country(w, trade, spot)
    if callings.like(trade) == "woodworker":
        w.x("UPDATE recipes SET known=1 WHERE teachers='[]' AND dc_unknown-dc<4 OR lower(name) IN ('spoon','wooden spoon','elder whistle','whistle','walking stick','mallet','axe handle')")
    for t in parts.KNOWN.get(callings.like(trade), ()):
        w.x("UPDATE recipes SET known=1 WHERE id=?", f"fit-{t}")
    w.x("UPDATE places SET known=1, visited=visited+1 WHERE id=?", spot)
    wild.outskirts(w)
    w.set("creatures", [])
    life.at_home(w, spot, settled or where == "hollin")
    for l in w.all("SELECT * FROM links WHERE hidden_dc=0 AND (a=? OR b=?)", spot, spot):
        w.x("UPDATE links SET known=1 WHERE id=?", l["id"])
        w.x("UPDATE places SET known=1 WHERE id=?", l["b"] if l["a"] == spot else l["a"])
    for it in [("belt knife", "tool", ["cut", "carve"], "steel"), ("tinderbox", "tool", ["fire"], ""), ("canvas bag", "container", [], "canvas"), ("heel of bread", "food", ["food"], ""), ("wool coat", "clothing", ["warm"], "wool"), ("leather boots", "clothing", ["boots"], "leather"), *kit]:
        slot = "worn" if it[1] == "clothing" else "belt" if "knife" in it[0] else "pack"
        i = make_item(w, it[0], it[1], it[2], "player", "player", slot, it[3])
        if len(it) > 4:
            w.x("UPDATE items SET qty=? WHERE id=?", it[4], i)
    w.set("left", {})
    w.set("opened", [])
    w.set("scars", [])
    carry.arrange(w)
    came = f"{name}, {'an' if trade[:1] in tuple('aeiou') else 'a'} {trade}, has lived here for years and knows everybody by name." if settled else f"{name} has come in off the road."
    w.x("INSERT INTO lines(turn,minute,place,speaker,kind,text,visible) VALUES(?,?,?,'','narration',?,1)", w.turn, w.minute, spot,
        f"{came} It is {rules.stamp(w, w.minute)}. This is {w.place(spot)['name']}: {w.place(spot)['description']}")


def new_place(w):
    """Somewhere people live that no character has been or heard of, furthest from trodden ground first. It need not be written up yet."""
    rows = w.all("SELECT * FROM places WHERE known=0 AND visited=0 AND indoor=0 AND kind IN ('hamlet','town','village') ORDER BY id")
    been = w.all("SELECT x,y FROM places WHERE visited>0")
    far = lambda p: min([(p["x"] - b["x"]) ** 2 + (p["y"] - b["y"]) ** 2 for b in been] or [0])
    full = {r["place_id"] for r in w.all("SELECT DISTINCT place_id FROM area_lore")}
    return sorted(rows, key=lambda p: (p["id"] not in full, -far(p), p["id"]))
