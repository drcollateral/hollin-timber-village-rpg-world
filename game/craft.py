"""How well a thing is made, and how the player gets better. All of it is decided here, by dice and by facts about the work.

Finishing a piece always gives you the piece. One roll, when it is finished, says how good it is:
    2d10 + woodwork + how the work went (-2 to +2) + one for each thing that was right about the work, against the difficulty of the piece.
Being a master (woodwork 8) opens masterwork. A natural 20 with everything right is the only way to perfect."""
import json

from . import gear, manifest, rules, social

TIERS = ("crude", "poor", "plain", "good", "fine", "masterwork", "perfect")
WAGE = (.5, .8, 1, 1.1, 1.2, 1.4, 1.4)       # what the shop allows you for a piece made from its own stock
MASTER, PRACTISED, TOP = 8, 5, 10
NEED = (10, 15, 25, 40, 60, 90, 130, 180, 240, 300)  # hours of practice from each level to the next
POINT, DAILY = 4, 3                          # other skills: hours one honest try is worth, and tries that count in a day
EDGED = {"carve", "chisel", "cut", "gouge", "plane", "saw", "shape"}
RIGHT = dict(wood="choice wood", edges="keen edges", light="daylight", clear="rested, fed and warm", care="unhurried", practised="a piece you know well")


def word(level):
    return ("untried", "a beginner", "a beginner", "capable", "capable", "skilled", "skilled", "expert", "a master", "a master", "a grand master")[max(0, min(TOP, level))]


# ------------------------------------------------------------ getting better
def practise(w, skill, hours, c):
    me = w.me
    level = me["skills"].get(skill)
    if level is None or level >= TOP or hours <= 0:
        return
    done = me.setdefault("practice", {}).get(skill, 0) + hours
    while level < TOP and done >= NEED[level]:
        done -= NEED[level]
        level += 1
        c.rolls.append(f"{skill.capitalize()} is now {level}: you are {word(level)}")
    me["skills"][skill], me["practice"][skill] = level, round(done, 2)
    w.set("player", me)


def tried(w, skill, dc, c):
    """A real try at something teaches a little, a few times a day. Things too easy for you teach nothing."""
    today, log = rules.day(w.minute), w.get("tried", {})
    if log.get("day") != today:
        log = {"day": today}
    if skill == "woodwork" or dc < 6 + w.me["skills"].get(skill, 0) or log.get(skill, 0) >= DAILY:
        return
    log[skill] = log.get(skill, 0) + 1
    w.set("tried", log)
    practise(w, skill, POINT, c)


def bench_hours(w, hours, dc, c):
    """Hours at the wood. You learn faster beside the master of the shop, and from work that stretches you."""
    beside = any(n["id"] == "odrun" for n in w.present())
    practise(w, "woodwork", hours * (1.25 if beside else 1) * (1.25 if dc >= w.me["skills"]["woodwork"] + 9 else 1), c)


def skills(w):
    me = w.me
    return [dict(name=k, level=v, word=word(v), done=100 if v >= TOP else round(100 * me.get("practice", {}).get(k, 0) / NEED[v])) for k, v in me["skills"].items()]


# ------------------------------------------------------------ what was right about the work
def _pieces(w):
    return w.get("pieces", {})


def choose_wood(w, jid, careful, c):
    r = c.roll("wood", "timber", 12, "Choosing the wood", 2 if careful else 0)
    luck = 1 if r["margin"] >= 3 else -1 if r["margin"] <= -5 else 0
    p = _pieces(w)
    p[str(jid)] = dict(wood=luck, hours=0, edges=0, light=0, clear=0, care=0)
    w.set("pieces", p)
    c.fact({1: "The wood is a choice piece, straight and clean.", 0: "The wood is ordinary and will do.", -1: "The wood has a fault in it that you do not see until you have begun."}[luck])


def before(w):
    """How things stand as a stretch of work begins."""
    me = w.me
    return dict(edges=w.get("edge", 40) >= 50, light=rules.light(w, w.minute) == "daylight",
                clear=me["fatigue"] < 50 and me["hunger"] < 40 and me.get("cold", 0) < 20 and me.get("stage", -1) < 0)


def worked(w, jid, hours, was, careful):
    p = _pieces(w)
    d = p.setdefault(str(jid), dict(wood=0, hours=0, edges=0, light=0, clear=0, care=0))
    d["hours"] += hours
    for k, v in dict(**was, care=careful).items():
        d[k] += hours if v else 0
    w.set("pieces", p)
    dull(w, hours)


def dull(w, hours):
    w.set("edge", max(0, round(w.get("edge", 40) - 10 * hours, 1)))


def right(w, j):
    """Which of the six hold. Those about the working count if they held for at least half the hours."""
    d = _pieces(w).get(str(j["id"]), {})
    h = d.get("hours", 0)
    out = [k for k in ("edges", "light", "clear", "care") if h and d.get(k, 0) >= h / 2]
    if d.get("wood", 0) > 0:
        out.insert(0, "wood")
    if w.get("made", {}).get(j["output"], 0) >= PRACTISED:
        out.append("practised")
    return out, min(0, d.get("wood", 0))


# ------------------------------------------------------------ the finish
def tier(level, natural, margin, all_right):
    """level: woodwork. natural: the two dice alone, 2 to 20."""
    if natural == 20:
        return 6 if level >= MASTER and all_right else 5 if level >= MASTER else 4
    t = 0 if margin <= -7 else 1 if margin < 0 else 2 if margin < 6 else 3 if margin < 11 else 4
    if level >= MASTER and natural >= 26 - level and t == 4:  # 18 or more for a new master, 16 for the best there is
        t = 5
    return min(t, 1) if natural == 2 else t


def finish(w, j, rec, went, c):
    good, fault = right(w, j)
    made_tools = [i for i in manifest.carried(w) + manifest.items_at(w, w.here) if str(i["id"]) in w.get("gear", {}) and set(json.loads(i["tags"])) & set(json.loads(j["tools"]))]
    tools = gear.helps(w, made_tools)
    for i in made_tools:
        gear.used(w, i)
    level = w.me["skills"]["woodwork"]
    r = c.roll("finish", "woodwork", j["dc"], f"The finish of the {j['output']}", len(good) + fault + max(-2, min(2, went)) + tools, False)
    natural = sum(r["dice"])
    t = tier(level, natural, r["margin"], len(good) == len(RIGHT))
    if not rec["known"]:  # you cannot do better than you understand
        t = min(t, 3 if teacher(w, rec) or natural == 20 else 2)
    c.rolls[-1] += f": {TIERS[t]}" + (f" (in your favour: {', '.join(RIGHT[k] for k in good)})" if good else "") + (" (a natural 20)" if natural == 20 else "")
    made = w.get("made", {})
    made[j["output"]] = made.get(j["output"], 0) + 1
    w.set("made", made)
    p = _pieces(w)
    p.pop(str(j["id"]), None)
    w.set("pieces", p)
    study(w, rec, need(rec) * (1 if natural == 20 else .1), c)
    return t


def named(t, output):
    return output if t == 2 else f"{TIERS[t]} {output}"


def plain_price(w, j):
    return w.val("SELECT sell FROM recipes WHERE id=?", j["recipe"]) or j["hours"]


def seen_as(w, it, npc=None):
    """What anyone can see of a made thing. What it is worth is for each person to decide; no rule here says who wants what."""
    m = w.get("worth", {}).get(str(it["id"]))
    if not m:
        return ""
    look = ("It is crude: it barely does its job.", "It is poor work, and it shows.", "It is plain, sound work.", "It is good work, better than most.", "It is fine work.",
            "It is a masterwork. You may never have held a better one.", "It is perfect. There is no fault in it anywhere, and you have never seen that before.")[m["tier"]]
    feel = gear.tell(w, it, True) + " " if npc and any(x in npc["trade"].lower() + npc["roles"] for x in ("smith", "woodwright", "hunter", "bowyer", "soldier", "trapper", "carpenter")) else ""
    return (f"{feel}A plain {m['kind']} goes for about {rules.money(m['plain'])}. {look} What it is worth to you is your own affair: whether you have any use for one, whether you are somebody who cares about such a thing, "
            "and what else that money has to do. Most people want what does the job, and pay what the job is worth, however well a thing is made. ")


def renown(w, name, t):
    """People who see a masterwork talk about it."""
    if t >= 5:
        seen = [n["id"] for n in w.present()]
        if seen:
            social.add_fact(w, f"{w.me['name']} made a {name} that is as good as anybody here has ever seen.", 0, seen, ["player"])


# ------------------------------------------------------------ knowing how
FILLER = {"a", "an", "the", "small", "simple", "plain", "new", "wooden", "wood", "little", "some", "good", "of", "one", "my", "own"}


def _w(s):
    return [x for x in "".join(ch if ch.isalpha() else " " for ch in s.lower()).split() if x not in FILLER]


def same(detail, rec):
    """Whether what the player describes is a thing there is already a way of making."""
    d, names = _w(detail), [_w(rec["name"]), _w(rec["output"])]
    return bool(d) and any(n and d[-1].rstrip("s") == n[-1] and set(d[:-1]) <= set(names[0] + names[1]) for n in names)


def method(w, target, detail, a):
    """The way of making something: one the player knows, one they do not, or one nobody here has and they must invent."""
    if target.startswith("r:"):
        rec = w.one("SELECT * FROM recipes WHERE id=?", target[2:])
        if rec:
            return rec
    if not _w(detail):
        return None
    for rec in w.all("SELECT * FROM recipes"):
        if same(detail, rec):
            return rec
    dc = max(8, rules.DIFFICULTY[a.difficulty])
    hours = max(.5, min(80, a.hours or 4))
    name = " ".join(detail.lower().split()).removeprefix("a ").removeprefix("an ").removeprefix("the ")
    rid = f"own{w.val('SELECT COUNT(*) FROM recipes')}"
    return dict(id=rid, name=name, hours=hours, dc=dc, dc_unknown=dc + 4, materials=json.dumps({m: 1 for m in a.materials if m}),
                tools=json.dumps([t for t in a.tools if t]), output=name, known=0, teachers="[]", sell=hours, note="", new=True)


def keep(w, rec):
    if rec.pop("new", None):
        cols = ("id", "name", "hours", "dc", "dc_unknown", "materials", "tools", "output", "known", "teachers", "sell", "note")
        w.x(f"INSERT INTO recipes({','.join(cols)}) VALUES({','.join('?' * len(cols))})", *(rec[k] for k in cols))


def need(rec):
    """Hours of being shown how. Working it out alone takes about three times as long."""
    return max(3, rec["hours"] * 2)


def ready(w, rec):
    return w.me["skills"]["woodwork"] >= rec["dc"] - 9


def can_teach(w, npc, rec):
    return npc["id"] in json.loads(rec["teachers"]) or same(w.get("skilled", {}).get(npc["id"], ""), rec)


def teacher(w, rec):
    L = w.get("lessons", {})
    n = w.npc(L.get(rec["id"]) or next((who for thing, who in L.items() if thing.startswith("thing:") and same(thing[6:], rec)), ""))
    return n if n and n["place"] == w.here and any(p["id"] == n["id"] for p in w.present()) else None


def grasp(w, rec):
    return min(1, w.get("learning", {}).get(rec["id"], 0) / need(rec))


def study(w, rec, hours, c):
    """Get nearer to knowing how. Hands that are not ready for it learn at half the pace."""
    if rec["known"] or hours <= 0:
        return
    L = w.get("learning", {})
    L[rec["id"]] = round(L.get(rec["id"], 0) + hours * (1 if ready(w, rec) else .5), 2)
    w.set("learning", L)
    if L[rec["id"]] >= need(rec):
        w.x("UPDATE recipes SET known=1 WHERE id=?", rec["id"])
        rec["known"] = 1
        c.rolls.append(f"You know how to make this now: {rec['name']}")
        c.fact(f"You understand now how a {rec['name']} is made{': ' + rec['note'] if rec['note'] else ''}.")


def look_over(w, it, c):
    """A finished example teaches a little, once."""
    done = w.get("looked", [])
    for rec in w.all("SELECT * FROM recipes WHERE known=0"):
        if rec["id"] not in done and it["kind"] != "material" and same(it["name"], rec):
            w.set("looked", done + [rec["id"]])
            c.fact(f"You look at how it is put together, and see something of how a {rec['name']} might be made.")
            study(w, rec, need(rec) * .1, c)
            return
