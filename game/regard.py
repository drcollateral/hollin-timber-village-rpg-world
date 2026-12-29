"""How people feel about the player and about one another, from what has really passed between them, and favours asked of them.

Trust runs from -5 to 5 and is kept in `relations` once anything has moved it. Until then those who have always lived in one town have a modest feeling about each other, worked out when it is asked for and always the same.
In meta: `warmed` {who:what: the day it last counted}, `owed` {who: good turns the player owes them; below nought they owe the player}, `favours` [asked and not yet settled], `outcomes` [settled, and not yet known to the player],
`did` [settled, for those who did or did not do it], `borrowed` {item: whose it is and through whom}, `promised` {who: coin offered for a favour that was done}, `awaiting` {who: the turn they asked the player something}."""
import json
import math
import re

from . import rules, social, vectors
from .db import asleep

# what: (how much, whether only once a day)
MOVES = dict(felt=(.5, False), talk=(.1, True), trade=(.08, True), gift=(.3, True), meal=(.15, True), water=(.3, True), kept=(.3, False), returned=(.25, False), ignored=(-.12, True), late=(-.5, False), broke=(-1, False))
KIND = re.compile(r"\b(kind|kindly|gentle|generous|soft-hearted|warm|helpful|patient|open-handed|good-natured|cheerful|cannot say no)\b", re.I)
SOUR = re.compile(r"\b(sour|mean|grudg\w*|close-fisted|stingy|tight-fisted|proud|quarrelsome|sharp-tongued|suspicious|resent\w*|bitter|impatient|short-tempered|surly|cold)\b", re.I)
WARM = re.compile(r"\b(friends?|fond|trusts?|loves?|loved|helps?|helped|sister|brother|mother|father|son|daughter|wife|husband|cousin|aunt|uncle|taught|kind)\b", re.I)
COLD = re.compile(r"\b(cheat\w*|quarrel\w*|hates?|dislike\w*|distrust\w*|grudge|rivals?|lied|stole|resent\w*|never paid|feud|avoids?|jealous\w*|blames?|angry)\b", re.I)
SEEMS = ((-3, "cannot stand you"), (-1.75, "does not like you"), (-.6, "is cool with you"), (.6, "is civil with you, and no more"), (1.6, "is friendly enough with you"), (3, "likes you"), (4.4, "trusts you"), (9, "trusts you as they trust few"))
LEND_DAYS, PAY_DAYS = 3, 3
USED_UP = ("food", "drink", "material", "fuel", "plant")
FOUR = 4  # turns of talk before the player can tell what somebody is like


# ------------------------------------------------------------ how people feel
def nature(npc):
    """1 for somebody it comes easily to, to do a good turn; -1 for somebody it does not."""
    said = f"{npc['persona']} {npc['voice']}"
    return max(-1, min(1, len(KIND.findall(said)) - len(SOUR.findall(said))))


def at_first(w, a, b):
    """What years in one small town have left between two people that nobody has written anything of. Not everybody is liked, and it need not be the same both ways."""
    from . import names
    x = w.npc(a)
    if not x or x["is_local"]:
        return 0  # Hollin's own web was written by hand
    if b == "player":
        if not names.neighbour(w, x):
            return 0
        r = rules.rng(w, "first", a, "player", w.get("life_day", 0))
        return round(max(-2, min(2, r.gauss(.15, 1.05) + .4 * nature(x))), 1)
    y = w.npc(b)
    if not y or y["is_local"] or not x["home"] or not y["home"] or y["home"] != x["home"] and y["home"] not in w.near(1, x["home"]):
        return 0
    both, own = rules.rng(w, "first", *sorted((a, b))).gauss(.3, .8), rules.rng(w, "first own", a, b).gauss(0, .5)
    return round(max(-2.5, min(2.5, both + own + .3 * nature(x))), 1)


def tie(w, a, b, note):
    """How warm a tie is between two people of whom somebody has written one line."""
    r = rules.rng(w, "tie", a, b).gauss(.6, .8) + 1.2 * bool(WARM.search(note)) - 2 * bool(COLD.search(note))
    return round(max(-3, min(4, r)), 1)


def grow(w, nid, what, times=1):
    """Something has passed between the player and somebody. The better they already like the player, the less one more kindness adds."""
    n = w.npc(nid)
    if not n or n["doing"] == "dead":
        return
    d, once = MOVES[what]
    if once:
        day, key, warmed = rules.day(w.minute), f"{nid}:{what}", w.get("warmed", {})
        if warmed.get(key) == day:
            return
        w.set("warmed", {**{k: v for k, v in warmed.items() if v == day}, key: day})
    t = social.feeling(w, nid, "player")
    social.shift(w, nid, "player", round(d * times * (1 - max(0, t) / 5 if d * times > 0 else 1), 3))


def turn_done(w, nid, n):
    """A good turn between them. n above nought: they did the player one; below: the player did it."""
    owed = w.get("owed", {})
    w.set("owed", {k: v for k, v in {**owed, nid: max(-3, min(3, owed.get(nid, 0) + n))}.items() if v})


def seems(w, npc):
    """How somebody seems towards the player, in words, or '' if they have hardly met."""
    from . import names, prompts
    if npc["doing"] == "dead" or not names.neighbour(w, npc) and not prompts.exchanges(w, npc):
        return ""
    t = social.feeling(w, npc["id"], "player")
    return "Seems to be somebody who " + next(s for lim, s in SEEMS if t < lim) + "."


def talked(w, c, spoken):
    """Time spent, and a question let go by."""
    for nid in spoken:
        if c.spoke and nid in c.addressed:
            grow(w, nid, "talk")
    waiting = w.get("awaiting", {})
    for nid, t in waiting.items():
        n = w.npc(nid)
        if t == w.turn - 1 and n and not asleep(n) and not c.spoke and nid not in c.addressed and not c.seen.cut:
            grow(w, nid, "ignored")
    if waiting:
        w.set("awaiting", {k: t for k, t in waiting.items() if t >= w.turn})


def asked_player(w, nid, reaction, said):
    if "?" in said and reaction.addressing.strip().lower() == "player":
        w.set("awaiting", {**w.get("awaiting", {}), nid: w.turn})


def given(w, who, it, was_theirs):
    """The player has put something into somebody's hands."""
    if was_theirs or str(it["id"]) in w.get("borrowed", {}):
        return
    grow(w, who["id"], "gift")
    turn_done(w, who["id"], -1)


def ate(w, c):
    """Whoever sat and talked with the player over it."""
    names_ = {r["speaker"] for r in w.all("SELECT DISTINCT speaker FROM lines WHERE kind='voice' AND place=? AND turn>=?", w.here, w.turn - 2)}
    for n in w.present():
        if n["name"] in names_ or n["id"] in c.addressed:
            grow(w, n["id"], "meal")


def paid(w, nid, copper):
    p = w.get("promised", {}).get(nid)
    if p and copper >= p["copper"]:
        w.set("promised", {k: v for k, v in w.get("promised", {}).items() if k != nid})
        grow(w, nid, "kept")
        turn_done(w, nid, -1)


# ------------------------------------------------------------ asking a favour
def _words(s):
    return set(re.findall(r"[a-z]+", s.lower())) - {"a", "an", "the", "of", "my", "her", "his", "their", "your", "some", "good", "old", "borrowed"}


def _find(w, said, who):
    """What was asked for, and whose: their own, a neighbour's, or something on sale that could be lent. (item id, price id, owner)"""
    want = _words(said)
    if not want:
        return None, None, None
    near = json.dumps(sorted(w.near(1)))
    rows = w.all("""SELECT i.*, n.id AS nid FROM items i JOIN npcs n ON n.id=i.owner WHERE i.qty>0 AND i.kind NOT IN ('fixture','carcass','clothing') AND i.holder_type IN ('npc','place') AND n.doing<>'dead'
                    AND n.home IN (SELECT value FROM json_each(?)) ORDER BY i.id""", near)
    rows = [i for i in rows if want <= _words(i["name"]) and str(i["id"]) not in w.get("borrowed", {})]
    if rows:
        i = min(rows, key=lambda i: (i["nid"] != who["id"], -social.feeling(w, who["id"], i["nid"])))
        return i["id"], None, i["nid"]
    for p in w.all("SELECT * FROM prices WHERE kind IN ('tool','made','container') AND stock>0 AND place IN (SELECT value FROM json_each(?)) ORDER BY id", near):
        n = w.npc(p["seller"])
        if want <= _words(p["name"]) and n and n["doing"] != "dead":
            return None, p["id"], n["id"]
    return None, None, None


def ask(w, a, c):
    """The player asks somebody for something to be done, now or while they are away."""
    from . import actions, sim
    who = actions.person(w, a.to) or actions.person(w, a.target)
    if not who or asleep(who):
        c.fact("There is nobody here to ask that of." if not who else f"{sim.label(who)} is asleep.")
        return
    c.addressed.append(who["id"])
    own, thing = actions.item(w, a.target), actions._plain(w, a.target) if a.target and a.target != a.to else ""
    f = dict(npc=who["id"], what=a.detail.strip().rstrip(".") or f"see to the {thing}", item=None, price=None, owner=None, name="", where=None, dc=rules.DIFFICULTY[a.difficulty], copper=max(0, a.copper), turn=w.turn, minute=w.minute, due=None, said=None)
    if own and own["holder_type"] == "player":
        iid = actions.move_item(w, own, "npc", who["id"], "pack", a.quantity if a.quantity >= 1 else 1)
        w.x("UPDATE items SET owner='player' WHERE id=?", iid)
        f.update(item=iid, owner="player", name=own["name"])
        c.fact(f"{sim.label(who)} has the {own['name']} from you for it.")
    elif own:
        f.update(item=own["id"], owner=own["owner"] or "", name=own["name"])
    elif thing:
        i, p, o = _find(w, thing, who)
        name = w.val("SELECT name FROM items WHERE id=?", i) if i else w.val("SELECT name FROM prices WHERE id=?", p) if p else thing
        f.update(item=i, price=p, owner=o, name=name)
    if f["name"]:
        p = w.place(a.where) if a.where else None
        f["where"] = p["id"] if p and p["id"] in w.near(3) else w.here
    w.set("favours", w.get("favours", []) + [f])
    c.fact(f"You ask {sim.label(who)} a favour: {f['what']}" + (f", for {rules.money(f['copper'])}" if f["copper"] else "") + ". Whether it is done is up to them, and you will know when you see.")
    c.pass_time(1)


def answered(w, reactions):
    """What those who were asked mean to do about it. Whoever gives no answer has not said no."""
    L, keep = w.get("favours", []), []
    for f in L:
        if f["said"] is None:
            r = reactions.get(f["npc"])
            f["said"] = r.favour if r else "none"
            if f["said"] == "no":
                vectors.remember(w, f["npc"], f"{_them(w, f['npc'])} asked you a favour ({f['what']}), and you would not.", "event")
                _give_back(w, f)
                continue
            f["due"] = _when(w, f)
        keep.append(f)
    if L:
        w.set("favours", keep)


def _give_back(w, f):
    """Something of the player's own that was handed over for it is set down where they are."""
    if f["owner"] == "player" and f["item"]:
        w.x("UPDATE items SET holder_type='place',holder_id=?,slot='',owner='player' WHERE id=? AND holder_type='npc'", w.here, f["item"])


def _when(w, f):
    """A sensible hour for it: not at once, by day, and with everybody up who has to be."""
    from . import sim
    r = rules.rng(w, "favour at", f["npc"], f["minute"])
    t = w.minute + {8: 45, 11: 90, 14: 150, 17: 240}.get(f["dc"], 360) + r.randint(0, 60)
    who = [n for i in (f["npc"], f["owner"]) if i not in (None, "", "player") and (n := w.npc(i))]
    for _ in range(24 * 6):
        if 390 <= rules.tod(t) <= 1230 and not any(asleep(dict(doing=sim.scheduled(n, t)[1])) for n in who):
            break
        t += 30
    return t


def _them(w, nid):
    n = w.npc(nid)
    return w.me["name"] if n and n["knows_player"] else "The stranger"


def _weighed(w, f):
    """Everything that counts for or against it: [(how much, in plain words)]."""
    from . import names, prompts, sim
    n = w.npc(f["npc"])
    t, out, owed = social.feeling(w, f["npc"], "player"), [], w.get("owed", {}).get(f["npc"], 0)
    knows = names.neighbour(w, n) or prompts.exchanges(w, n) >= FOUR
    like = max(-5, min(5, round(t * 1.2)))
    if like:
        out.append((like, ("likes you" if t < 3 else "trusts you") if like > 1 else "thinks well enough of you" if like > 0 else "is a little cool with you" if like == -1 else "does not like you"))
    if f["said"] == "yes":
        out.append((6, "gave you their word"))
    if owed < 0:
        out.append((min(3, 1 - owed), "owes you a good turn"))
    elif owed > 0:
        out.append((-min(3, owed), "has done you a turn already, and not had one back"))
    if f["copper"]:
        out.append((1 if f["copper"] < 10 else 2 if f["copper"] < 30 else 3, f"stands to get {rules.money(f['copper'])} for it"))
    if nature(n):
        out.append((nature(n) * 2, ("is the sort to do a good turn" if nature(n) > 0 else "is not one to go out of their way") if knows else "has a way of their own about such things"))
    if f["owner"] not in (None, "", "player", f["npc"]):
        o = w.npc(f["owner"])
        m = max(-3, min(3, round((social.feeling(w, f["npc"], f["owner"]) + social.feeling(w, f["owner"], f["npc"])) / 2 * 1.5)))
        out.append((m - 1, f"has to borrow it of {sim.label(o)}" + (", and they get on" if m > 0 else ", and they do not get on" if m < 0 else "") if knows else "has to borrow it of somebody"))
    return [x for x in out if x[0]]


TROUBLE = {8: "It is hardly any trouble.", 11: "It is some trouble.", 14: "It is a good deal of trouble.", 17: "It is a great deal to ask.", 20: "It is more than most would do for anybody."}


def _settle(w, f, seen):
    from . import actions, sim
    n = w.npc(f["npc"])
    if not n or n["doing"] == "dead":
        return
    parts = _weighed(w, f)
    r = rules.roll(w, "favour", sum(x for x, _ in parts), f["dc"])
    ok, him, why = r["ok"], _them(w, f["npc"]), ""
    it = w.one("SELECT * FROM items WHERE id=? AND qty>0", f["item"]) if f["item"] else None
    if ok and f["name"]:
        p = w.one("SELECT * FROM prices WHERE id=? AND stock>0", f["price"]) if f["price"] else None
        if p:
            w.x("UPDATE prices SET stock=stock-1 WHERE id=?", p["id"])
            it = w.one("SELECT * FROM items WHERE id=?", actions.make_item(w, p["name"], p["kind"], json.loads(p["tags"] or "[]"), "npc", f["npc"], "pack", p["material"] or "", p["seller"]))
        if not it or it["holder_type"] == "player":
            ok, why = False, "there was none to be had"
        else:
            if it["qty"] > 1:
                it = w.one("SELECT * FROM items WHERE id=?", actions.move_item(w, it, "npc", f["npc"], "pack", 1))
            w.x("UPDATE items SET holder_type='place',holder_id=?,slot='',inside=0,hidden=0,rest_type=NULL WHERE id=?", f["where"], it["id"])
            if it["kind"] in USED_UP:  # nobody wants a loaf back
                w.x("UPDATE items SET owner='player' WHERE id=?", it["id"])
            elif f["owner"] not in ("player", "", None):
                w.set("borrowed", {**w.get("borrowed", {}), str(it["id"]): dict(owner=f["owner"], by=f["npc"], minute=w.minute, rest=[it["rest_type"], it["rest_id"], it["rest_slot"]], late=False)})
            if f["owner"] not in (f["npc"], "player", "", None):
                vectors.remember(w, f["owner"], f"{n['name']} {'had' if it['kind'] in USED_UP else 'had the loan of'} your {it['name']} for {him}.", "event")
            if w.here == f["where"] and seen is not None:
                w.x("UPDATE npcs SET place=?, doing=?, held_until=? WHERE id=?", w.here, f"leaving the {it['name']}", w.minute + 10, f["npc"])
                seen.add(f"{sim.label(n)} comes with the {it['name']}, and leaves it.")
    if ok:
        turn_done(w, f["npc"], 1)
        if f["copper"]:
            w.set("promised", {**w.get("promised", {}), f["npc"]: dict(copper=f["copper"], by=w.minute + PAY_DAYS * 1440, what=f["what"])})
    against = min((x for x in parts if x[0] < 0), default=None)
    why = why or ("" if ok else "it was too much to ask, the way things stand between you" if against and against[0] <= -2 else "the day went, and it was not done")
    vectors.remember(w, f["npc"], f"{him} asked you a favour ({f['what']}), and you " + ("did it." if ok else f"did not do it: {why}." + (" You had said you would." if f["said"] == "yes" else "")), "event")
    good, bad = [f"{t} ({x:+d})" for x, t in parts if x > 0], [f"{t} ({x:+d})" for x, t in parts if x < 0]
    line = (f"Whether {sim.label(n)} would do it ({f['what']}): {r['dice'][0]}+{r['dice'][1]}{r['bonus']:+d} = {r['total']} against {f['dc']}: {'done' if ok else 'not done'}. {TROUBLE.get(f['dc'], '')}"
            + (f" For it: {'; '.join(good)}." if good else "") + (f" Against it: {'; '.join(bad)}." if bad else ""))
    row = dict(npc=f["npc"], what=f["what"], ok=ok, why=why, where=f["where"], name=it["name"] if it else f["name"], line=line, minute=w.minute)
    w.set("outcomes", w.get("outcomes", []) + [row])
    w.set("did", [x for x in w.get("did", []) if w.minute - x["minute"] < 5 * 1440] + [{k: row[k] for k in ("npc", "what", "ok", "why", "minute")}])


def hour(w, seen=None):
    """Favours come due; borrowed things and promised coin run late."""
    L = w.get("favours", [])
    due = [f for f in L if f["due"] is not None and f["due"] <= w.minute]
    if due:
        w.set("favours", [f for f in L if f not in due])
        for f in due:
            _settle(w, f, seen)
    B = w.get("borrowed", {})
    if B:
        left = {}
        for i, b in B.items():
            it, o = w.one("SELECT * FROM items WHERE id=?", int(i)), w.npc(b["owner"])
            if not o or o["doing"] == "dead":
                continue
            if not it or it["qty"] <= 0:
                for who in {b["owner"], b["by"]}:
                    grow(w, who, "broke")
                continue
            if it["holder_type"] == "npc" and it["holder_id"] in (b["owner"], b["by"]) or it["holder_type"] == "place" and it["holder_id"] in (o["home"], b["rest"][1]) and w.minute - b["minute"] > 60:
                w.x("UPDATE items SET owner=?,rest_type=?,rest_id=?,rest_slot=? WHERE id=?", b["owner"], *b["rest"], int(i))
                if it["holder_id"] == b["by"] != b["owner"]:
                    w.x("UPDATE items SET holder_id=? WHERE id=?", b["owner"], int(i))
                for who in {b["owner"], b["by"]}:
                    if not b["late"]:
                        grow(w, who, "returned")
                    vectors.remember(w, who, f"{_them(w, who)} brought back the {it['name']}{', and late' if b['late'] else ' in good time'}.", "event")
                continue
            if not b["late"] and w.minute - b["minute"] > LEND_DAYS * 1440:
                b["late"] = True
                for who in {b["owner"], b["by"]}:
                    grow(w, who, "late")
                    vectors.remember(w, who, f"{_them(w, who)} has still not brought back the {it['name']}.", "event")
            left[i] = b
        w.set("borrowed", left)
    P = w.get("promised", {})
    over = [k for k, p in P.items() if p["by"] <= w.minute]
    for k in over:
        grow(w, k, "broke")
        vectors.remember(w, k, f"{_them(w, k)} offered you {rules.money(P[k]['copper'])} to {P[k]['what']}. You did it, and were never paid.", "event")
    if over:
        w.set("promised", {k: p for k, p in P.items() if k not in over})


def tell(w, c):
    """What the player finds out: when they come to where it was to be left, or meet whoever they asked."""
    from . import sim
    L, here = w.get("outcomes", []), {n["id"] for n in w.present()}
    now = [x for x in L if x["where"] == w.here or x["npc"] in here]
    for x in now:
        who = sim.label(w.npc(x["npc"]))
        c.rolls.append(x["line"])
        at = x["where"] == w.here
        c.fact((f"{who} has done what you asked: the {x['name']} is {'here, left for you' if at else 'where you asked for it'}." if x["name"] else f"{who} has done what you asked ({x['what']}).") if x["ok"]
               else f"The {x['name']} you asked {who} for is not here." if at and x["name"] and x["npc"] not in here else f"{who} has not done what you asked ({x['what']}): {x['why']}.")
    if now:
        w.set("outcomes", [x for x in L if x not in now])


def lent(w, it):
    return str(it["id"]) in w.get("borrowed", {})


def lines(w, npc):
    """For the person themselves: what has been asked of them, and what stands between them and the player."""
    L, nid = [], npc["id"]
    for f in w.get("favours", []):
        if f["npc"] == nid and f["said"] is None:
            o = w.npc(f["owner"]) if f["owner"] not in (None, "", "player", nid) else None
            L.append(f"They have just asked a favour of you: {f['what']}." + (f" You would have to borrow the {f['name']} from {o['name']}." if o else "") + (f" They offer {rules.money(f['copper'])}." if f["copper"] else "")
                     + " Set 'favour' to yes if you will do it, no if you will not, none if you would leave it open or not answer. Go by how you feel about them, how much trouble it is, and what sort of person you are. You do it later, not now.")
        elif f["npc"] == nid:
            L.append(f"They asked you to {f['what']}, and you have not got to it yet." + (" You said you would." if f["said"] == "yes" else ""))
    for x in w.get("did", []):
        if x["npc"] == nid and w.minute - x["minute"] < 3 * 1440:
            L.append(f"They asked you a favour ({x['what']}), and you did {'it' if x['ok'] else 'not do it: ' + x['why']}.")
    for i, b in w.get("borrowed", {}).items():
        if nid in (b["owner"], b["by"]):
            L.append(f"They have the loan of {'your' if nid == b['owner'] else w.npc(b['owner'])['name'] + chr(39) + 's'} {w.val('SELECT name FROM items WHERE id=?', int(i))}{', and it is late coming back' if b['late'] else ''}.")
    if nid in w.get("promised", {}):
        L.append(f"They still owe you the {rules.money(w.get('promised')[nid]['copper'])} they offered for a favour.")
    owed = w.get("owed", {}).get(nid, 0)
    if owed:
        L.append("They owe you a good turn." if owed > 0 else "You owe them a good turn.")
    return L


# ------------------------------------------------------------ worlds from before
def old(w):
    return w.get("regard") is None


def upgrade(w):
    """Those who have lived beside the player for years get the feeling they would have had, and those who have talked with them since get what that was worth."""
    from . import prompts
    # every tie the Round Table ever wrote was put down as exactly 1, whatever the line said
    for r in w.all("SELECT r.* FROM relations r JOIN npcs n ON n.id=r.a WHERE n.is_local=0 AND r.trust=1 AND r.note<>'' AND r.b IN (SELECT id FROM npcs)"):
        w.x("UPDATE relations SET trust=? WHERE a=? AND b=?", tie(w, r["a"], r["b"], r["note"]), r["a"], r["b"])
    if w.get("origin", "hollin") != "hollin":
        for r in w.all("SELECT a FROM relations WHERE b='player'"):  # nobody else has a row: theirs is worked out when it is asked for
            social.shift(w, r["a"], "player", at_first(w, r["a"], "player"))
        for n in w.all("SELECT * FROM npcs WHERE is_local=0 AND doing<>'dead' AND name IN (SELECT DISTINCT speaker FROM lines WHERE kind='voice' AND id>?)", w.get("life_from", 0)):
            t = prompts.exchanges(w, n)
            if t:
                social.shift(w, n["id"], "player", round(min(1, .08 * t), 2))
    w.set("regard", 1)
