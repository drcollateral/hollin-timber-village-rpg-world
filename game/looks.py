"""How the player's character looks, who can see it, and what grown people make of it.

The lasting look and the age are written once by the player. What changes with the day is worked out here. Whether anybody is drawn to them is each adult's
own, settled once by dice, known to that one person's prompt and to nobody else, and shown to the player only as things they could see.

THE AGE RULE. Everything below the line in this file is for people of 18 and over, by the ages stored in the world. `grown` is asked at every way in:
nobody younger has a leaning, is drawn, can be asked or can agree, hears the talk of it, or takes any part in a turn where it is in the air. Until the
player has given an age of 18 or more, none of it exists at all."""
import json
import re

from . import craft, harm, names, rules, social, vectors
from .db import asleep

ADULT = 18
_N = r"(?:\d|1[0-7]|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)"
YOUNG = re.compile(rf"\b{_N}[- ]years?[- ](?:old|of age)\b|\b(?:aged?|not yet|barely|only|just|pass(?:es)? for|taken for|could be|seems?|under) (?:about |around |a |an )*{_N}\b(?! (?:foot|feet|inch|stone|pound|finger|scar|teeth|tooth|word|year|hand|of))|\b(?:under|not yet|below) (?:18|eighteen)\b|\bchild(ish|like)?\b|\bkids?\b|\bunder-?age|\bschool(girl|boy)|\bteen|\bpre-?pubescent|\ba minor\b(?=\W*(?:$|[.,;]))|\bloli|\blittle (girl|boy)|\blooks? (about |around |like |no more than |maybe )*(a )?{_N}\b(?! (?:foot|feet))|\blooks? (about |far |much |too )*young", re.I)


# ------------------------------------------------------------ the look itself
def problem(age, text):
    """Why this cannot be somebody's look, in plain words, or nothing."""
    try:
        age = int(str(age).strip())
    except ValueError:
        return "Give an age in numbers."
    if not ADULT <= age <= 95:
        return "The character must be 18 or older."
    if not 10 <= len(text.strip()) <= 900:
        return "Describe how they look in 10 to 900 characters."
    if YOUNG.search(text):
        return "The description must be of a grown person."
    return ""


def put(w, age, text):
    """Set once in a life."""
    if w.me.get("look"):
        return "How they look is settled already."
    bad = problem(age, text)
    if bad:
        return bad
    me, age = w.me, int(str(age).strip())
    text = re.sub(rf"^\W*{re.escape(me['name'])}\W+{age}\W+", "", " ".join(text.split()))
    me["age"], me["look"] = age, text
    w.set("player", me)
    return ""


def today(w):
    """What anybody would see of them just now besides the lasting things: clothes, dirt, tiredness, scars."""
    me, out = w.me, []
    for i in w.all("SELECT * FROM items WHERE holder_type='player' AND slot='worn' AND kind='clothing' AND qty>0 ORDER BY id"):
        q = craft.quality(w, i)
        state = "" if i["cond"] > 70 else "worn " if i["cond"] > 35 else "ragged "
        out.append(f"{state}{i['name']}" + ("" if q in (None, 2) else f" ({craft.TIERS[q]} work)"))
    grime, dust = me.get("grime", 20), me.get("dust", 0)
    out.append("freshly washed" if grime < 5 else "clean enough" if grime < 40 else "grubby from the day" if grime < 75 else "dirty, and smells of work")
    if dust >= 20:
        out.append("sawdust and shavings on them" if dust < 60 else "covered in sawdust")
    if me["fatigue"] >= 72:
        out.append("worn out" if me["fatigue"] >= 93 else "tired about the eyes")
    if w.get("scars"):
        out.append("scarred: " + ", ".join(w.get("scars")))
    return out


def seen(w, npc):
    """What this one villager can see of the player, who is in front of them. A child is told only the plain things."""
    p, called = w.place(w.here), w.me["name"] if npc["knows_player"] else "the stranger"
    if not p["indoor"] and rules.light(w, w.minute) == "dark":
        return [f"  It is too dark to see more of {called} than a shape."]
    L = [f"  How {called} looks today: {', '.join(today(w))}."]
    if on(w) and grown(npc):
        L.insert(0, f"  To look at: about {w.me['age']}. " + re.sub(rf"\b{re.escape(w.me['name'])}\b", called, w.me["look"]))
    return L


def wear_on(me, minutes, activity):
    """Dirt gathers on whoever works."""
    me["grime"] = min(100, me.get("grime", 20) + minutes * {"work": .12, "travel": .05}.get(activity, .01))
    if activity == "work":
        me["dust"] = min(100, me.get("dust", 0) + minutes * .25)


# ============================================================ grown people only, from here down
def grown(n):
    """By the age that is written down. One that is missing does not count as grown."""
    return bool(n) and (n.get("age") or 0) >= ADULT


def on(w):
    return grown(w.me) and bool(w.me.get("look"))


KINDS = ("interested", "not", "uneasy", "faithful")
DRAWS = ("somebody who has taken some care over how they are dressed", "being listened to, and having it remembered later", "good work, done without showing off", "somebody who laughs easily",
         "steadiness, and a person who does what they said", "being needed for something", "somebody who looks straight at you", "clean hands and a washed face", "somebody a little out of the ordinary", "quiet, and no fuss")
OFF = ("being flattered", "being hurried", "dirt and sweat", "fine clothes on a working day", "loudness", "being asked for things", "being touched before you know somebody", "talk behind people's backs")
AFTER = ("You have grown fond, more than you meant to.", "You half expect it again, and it would sting to be passed over.", "You think of it as a good thing that happened, and ask nothing more.", "You are sorry for it, and wish it had not happened.")
MARRIED = re.compile(r"\byour (?:husband|wife)\b|\b(?:are|been|were|got) married\b", re.I)
KIN = re.compile(r"\b(?:brother|sister|mother|father|son|daughter|uncle|aunt|cousin|nephew|niece|grand\w+)\b", re.I)
LOST = re.compile(r"\blate\b|\bdead\b|\bdied\b|\bburied\b|\bwidow", re.I)
NAMED = re.compile(r"\byour (?:husband|wife),? ([A-Z][a-z]+)|\b([A-Z][a-z]+),? (?:who is )?your (?:husband|wife)\b|[Mm]arried to ([A-Z][a-z]+)")


def partner(w, n):
    """(whether they are married, the id of the husband or wife if that is somebody in the world), from what is written about them."""
    said = [s for t in (n["persona"], n["private"], *[r["note"] for r in w.all("SELECT note FROM relations WHERE a=?", n["id"])]) for s in re.split(r"[.;\"]", t or "") if MARRIED.search(s) and not LOST.search(s)]
    for s in said:
        m = NAMED.search(s)
        if m:
            p = w.one("SELECT * FROM npcs WHERE id<>? AND name LIKE ? AND (home=? OR is_local=?)", n["id"], next(g for g in m.groups() if g) + " %", n["home"], n["is_local"])
            if grown(p):
                return True, p["id"]
    # otherwise the one grown person of the same name under the same roof, unless they are said to be some other kin
    name = n["name"].split()[-1]
    near = [p for p in w.all("SELECT * FROM npcs WHERE id<>? AND home=? AND name LIKE ? ORDER BY id", n["id"], n["home"], f"% {name}") if grown(p) and abs(p["age"] - n["age"]) <= 20
            and not any(KIN.search(r["note"] or "") for r in w.all("SELECT note FROM relations WHERE (a=? AND b=?) OR (a=? AND b=?)", n["id"], p["id"], p["id"], n["id"]))] if " " in n["name"] else []
    return bool(said or len(near) == 1), near[0]["id"] if len(near) == 1 else None


def leaning(w, n):
    """One of KINDS, or None for anybody under age. Always the same for the same two people."""
    if not on(w) or not grown(n):
        return None
    r = rules.rng(w, "leaning", len(w.get("lives", [])), n["id"])
    odds = (10, 10, 5, 75) if partner(w, n)[0] else (10, 65, 15, 10) if n["age"] >= 68 else (30, 45, 12, 13)
    return r.choices(KINDS, odds)[0]


def easy(w, n):
    """Some people are easily led by a bold sight, whatever else they are. Most are not, and nobody can tell by looking."""
    k = leaning(w, n)
    return k in ("interested", "faithful") and rules.rng(w, "easily led", len(w.get("lives", [])), n["id"]).random() < (.4 if k == "interested" else .15)


def bold(w, n):
    """A few grown people will use themselves to get what they want, or simply go after whom they like. It is their nature, whoever is there."""
    return on(w) and grown(n) and rules.rng(w, "bold", n["id"]).random() < .15 and leaning(w, n) in ("interested", "not")


def forward(w, n):
    """What this villager might do of their own accord: a set of deeds, empty for nearly everybody nearly always."""
    if not on(w) or not grown(n) or any(not grown(x) for x in w.present(awake=False)) or w.turn - w.get("forward", {}).get(n["id"], -99) < 12:
        return set()
    out = {"show_self", "ask_to_bed"} if bold(w, n) else set()
    if leaning(w, n) == "interested" and drawn(w, n["id"]) >= 3:
        out.add("ask_to_bed")
    return out


def offered(w, n):
    """Whether this villager has asked the player, just now."""
    o = w.get("offered") or {}
    return o.get("npc") == n["id"] and w.turn - o.get("turn", -9) <= 2


HIS = {"she/her": "her", "he/him": "his"}


def come_forward(w, n, deed, other=None):
    """A villager shows themselves or asks somebody to bed, the player if no other is given. (what is seen, note to the villager). It settles nothing for whoever it is aimed at."""
    from .sim import label
    if deed not in forward(w, n) or other and (not grown(other) or other["id"] == n["id"] or kin(w, n["id"], other["id"])):
        return "", "You think better of it. Do not write that you did it."
    w.set("forward", {**w.get("forward", {}), n["id"]: w.turn})
    w.grown_only = True  # from here on in this turn nobody under age has any part
    whom, them = (label(other), other["name"]) if other else ("you", w.me["name"])
    what = f"pulled {HIS.get(n['pronouns'], 'their')} clothes open to {them} on purpose" if deed == "show_self" else f"asked {them} to bed"
    saw = [x["id"] for x in w.present() if grown(x)]
    w.set("grown_facts", w.get("grown_facts", []) + [social.add_fact(w, f"{n['name']} {what}, at {w.place(w.here)['name']}.", 1, saw)])
    if other:
        led = rules.rng(w, "led by", n["id"], other["id"]).random() < .3 and not partner(w, other)[0]
        social.shift(w, other["id"], n["id"], .5 if led else -.5)
        vectors.remember(w, other["id"], f"{n['name']} {what.replace(them, 'you')}. " + ("It worked on you, more than you let on." if led else "It did nothing for you, and you thought the less of it."), "event")
    elif deed == "ask_to_bed":
        w.set("offered", dict(npc=n["id"], turn=w.turn))
    if deed == "show_self":
        return f"{label(n)} pulls {HIS.get(n['pronouns'], 'their')} clothes open to {whom} for a moment, on purpose, and lets it be seen.", f"You have just shown yourself to {them}. Say what you would say with it, or nothing. Do not describe it."
    return f"{label(n)} means it as a real question to {whom}.", f"You have made up your mind to ask {them} to bed. Ask it now, plainly enough to be understood, in your own way. They may say no, and then you leave it."


def kin(w, a, b):
    """Whether anything written anywhere hints that these two are related. When in doubt they are."""
    x, y = w.npc(a), w.npc(b)
    if x["name"].split()[-1] == y["name"].split()[-1]:
        return True
    named = lambda t, p: re.search(rf"\b{re.escape(p['name'].split()[0])}\b", t or "")
    texts = [(i, f"{r['persona']} {r['private']} {r['wants']}") for r in (x, y) for i in (r["id"],)] + [(r["npc_id"], r["text"]) for r in w.all("SELECT npc_id,text FROM secrets")]
    if any(KIN.search(r["note"] or "") for r in w.all("SELECT note FROM relations WHERE (a=? AND b=?) OR (a=? AND b=?)", a, b, b, a)):
        return True
    return any(KIN.search(t) and (i == a or named(t, x)) and (i == b or named(t, y)) for i, t in texts)


def couples(w):
    """Once a day: what grows between grown villagers by themselves, slowly and seldom. It gets about like anything else, and a husband or wife who hears minds."""
    if not on(w):
        return
    folk = [n for n in w.all("SELECT * FROM npcs WHERE (is_local=1 OR id IN (SELECT value FROM json_each(?))) AND doing<>'dead' ORDER BY id", json.dumps(w.get("neighbours") or [])) if grown(n)]
    warm, by = w.get("warm", {}), {n["id"]: n for n in folk}
    for i, a in enumerate(folk):
        for b in folk[i + 1:]:
            key = f"{a['id']}+{b['id']}"
            spark = rules.rng(w, "spark", key).random()
            if spark >= .03 or a["is_local"] != b["is_local"] or abs(a["age"] - b["age"]) > 25:  # nearly everybody, so nothing more is looked up
                continue
            if spark >= (.03, .01, .004)[partner(w, a)[0] + partner(w, b)[0]] or partner(w, a)[1] == b["id"] or kin(w, a["id"], b["id"]):
                continue
            v = warm.get(key, 0)
            if v < 4 and rules.rng(w, "warming", key, rules.day(w.minute)).random() < .08:
                warm[key] = v + 1
                social.shift(w, a["id"], b["id"], .5)
                social.shift(w, b["id"], a["id"], .5)
                for me, them in ((a, b), (b, a)):
                    vectors.remember(w, me["id"], (f"You have begun to look out for {them['name']}.", f"You and {them['name']} stood talking longer than there was any need to.", f"There is something between you and {them['name']} now, and you both know it.", f"You and {them['name']} have been to bed together.")[v], "event")
                if v == 3:
                    f = social.add_fact(w, f"{a['name']} and {b['name']} have been to bed together.", 3, [a["id"], b["id"]], [a["id"], b["id"]])
                    w.set("grown_facts", w.get("grown_facts", []) + [f])
                    w.set("pairs", w.get("pairs", []) + [dict(a=a["id"], b=b["id"], fact=f, known=[])])
            elif v == 4 and rules.rng(w, "seen together", key, rules.day(w.minute)).random() < .03:
                x = rules.rng(w, "seen by", key, rules.day(w.minute)).choice(folk)
                p = next((p for p in w.get("pairs", []) if (p["a"], p["b"]) == (a["id"], b["id"])), None)
                if p and x["id"] not in (a["id"], b["id"]):
                    w.x("INSERT OR IGNORE INTO fact_holders VALUES(?,?,NULL,?)", p["fact"], x["id"], w.minute)
    w.set("warm", warm)
    pairs = w.get("pairs", [])
    for p in pairs:
        for one, other in ((p["a"], p["b"]), (p["b"], p["a"])):
            s = partner(w, by[one])[1] if one in by else None
            if s and s not in p["known"] and w.val("SELECT 1 FROM fact_holders WHERE fact_id=? AND npc_id=?", p["fact"], s):
                p["known"].append(s)
                social.shift(w, s, one, -3)
                social.shift(w, s, other, -4)
                vectors.remember(w, s, f"You found out about {w.npc(one)['name']} and {w.npc(other)['name']}.", "event")
    w.set("pairs", pairs)


def bared(w, n):
    """The player has shown themselves to this person on purpose. It wins some over at once, does nothing for others, and gets about."""
    if not on(w) or not grown(n) or asleep(n):
        return
    k = leaning(w, n)
    if easy(w, n):
        w.set("drawn", {**w.get("drawn", {}), n["id"]: max(2, drawn(w, n["id"]))})
    elif k != "interested":
        social.shift(w, n["id"], "player", -1 if k == "uneasy" else -.5)
    w.set("bared", dict(npc=n["id"], turn=w.turn))
    saw = [x["id"] for x in w.present() if grown(x)]
    w.set("grown_facts", w.get("grown_facts", []) + [social.add_fact(w, f"{w.me['name']} bared their chest or more to {n['name']} on purpose, at {w.place(w.here)['name']}.", 1, saw)])


def drawn(w, nid):
    return w.get("drawn", {}).get(nid, 0)


def stir(w, n, d):
    """Being drawn takes days: one step up in a day at the most. Being put off can happen at any time."""
    k = leaning(w, n)
    if k not in ("interested", "faithful") or not d:
        return
    last = w.get("drew", {})
    if d > 0:
        if last.get(n["id"]) == rules.day(w.minute):
            return
        w.set("drew", {**last, n["id"]: rules.day(w.minute)})
    w.set("drawn", {**w.get("drawn", {}), n["id"]: max(0, min(6 if k == "interested" else 2, drawn(w, n["id"]) + (1 if d > 0 else -1)))})


def willing(w, n):
    """Whether it could be yes at all. Whether it is, that person decides."""
    return offered(w, n) or leaning(w, n) in ("interested", "faithful") and drawn(w, n["id"]) >= 2


def asked(w, n):
    a = w.get("asked") or {}
    return a.get("npc") == n["id"] and w.turn - a.get("turn", -9) <= 1


def inner(w, n):
    """What goes into this one person's own private prompt."""
    k = leaning(w, n)
    if not k:
        return []
    who = w.me["name"] if n["knows_player"] else "the stranger"
    r = rules.rng(w, "draws", len(w.get("lives", [])), n["id"])
    if k == "interested":
        a, b = r.sample(DRAWS, 2)
        L = [f"PRIVATE, and nobody knows it: something in you could lean towards {who}, the grown person they are now. What draws you is {a}, and {b}; what puts you off is {r.choice(OFF)}. {'' if easy(w, n) else 'Looks alone settle nothing.'}",
             ("So far it is hardly anything, and you may not have noticed it yourself.", "You have begun to notice when they are about.", "You think of them when they are not there.", "You would go out of your way for them, and it is getting hard to hide.")[min(3, (drawn(w, n["id"]) + 1) // 2)]]
    elif k == "faithful":
        L = [f"PRIVATE: you keep faith with somebody, as your own life would have it, living or dead, or with a promise to yourself. You may see well enough how {who} looks. If they try anything, it is not simple for you, and nearly always it is no."]
    elif k == "uneasy":
        L = [f"PRIVATE: that sort of attention from {who} makes you uncomfortable. If it comes, you get stiff, change the subject or go."]
    else:
        L = [f"PRIVATE: you have no interest of that kind in {who}, and will not have. If they try anything, turn it aside in your own way, kindly or not."]
    if easy(w, n):
        L.append("You are easily led by a bold sight, more than you would like. It can make you foolish: a lower price, a favour, a thing said that should not have been. You may be cross with yourself after.")
    b = w.get("bared") or {}
    if b.get("npc") == n["id"] and w.turn == b.get("turn"):
        L.append(f"{who} has just bared themselves to you, on purpose. " + ("It works on you, and you know it. Whether you do anything about it is yours to decide." if easy(w, n) else
                 "It surprises you. Take it as you truly would." if k == "interested" else "It does nothing for them with you, and you think the less of them. Embarrassed, amused, cross or sorry for them: be as you truly would."))
    L.append("Never say any of this outright. Where everybody knows everybody, people seldom make offers. If anything shows, it is a small thing anyone could see (manner), and most days nothing does. "
             "Set 'drew' to 1 or -1 only if something just now really drew you to them or put you off. If it moves you to some small favour, do it with a deed, no bigger than somebody with your purse could spare, and remember it. You may also see through it, and mind being used.")
    can = forward(w, n)
    if bold(w, n) and can:
        L.append("You are bolder than most. Now and then you use yourself to get what you want, a price, a favour, a secret, or because you like somebody. With show_self you let them see a little on purpose, with ask_to_bed you ask outright, "
                 "with deed_to 'player' or the name of a grown person here. Seldom, and only when you have a reason: most days, never.")
    elif can:
        L.append(f"It has gone far enough with you that you might ask {who} yourself, with ask_to_bed, if the moment were right and you had the nerve. Most people never do.")
    if offered(w, n):
        L.append(f"You have asked {who} to bed. If they say yes and you still would, use go_with. If they said no, that is the end of it, however you feel about it.")
    n_, last = lain(w, n["id"])
    if n_:
        L.append(f"You have been to bed with {who} {'once' if n_ == 1 else f'{n_} times'}, last on {rules.stamp(w, last)}. {rules.rng(w, 'after', n['id'], last).choice(AFTER)}")
    if asked(w, n):
        L.append(f"{who} has just plainly asked you to go with them. They are a grown {'neighbour' if names.neighbour(w, n) else 'person'} and you speak to them as one: never 'girl', 'lad', 'lass' or 'child'. " + ("If you truly would, now, with this person, use the deed go_with. If not, refuse as you would." if willing(w, n) else "You will not. Refuse as you would."))
    for x in known_affairs(w, n["id"]):
        other = w.npc(x["npc"])
        if partner(w, n)[1] == other["id"]:
            L.append(f"You know that {who} has been to bed with {other['name']}, who is married to you. You have not forgiven it. You will not sell to them, or do them any kindness.")
        elif k == "interested" and drawn(w, n["id"]) >= 3:
            L.append(f"You have heard about {who} and {other['name']}, and you are jealous. You may not admit it.")
    return L


# ------------------------------------------------------------ what the player tries
def stopped(w, acts, find):
    """Why a turn of this kind goes nowhere, or nothing. Asked before anything is written down, so that the whole turn is as if it had never been typed."""
    tried = [a for a in acts if a.advance != "none"]
    if not tried:
        return ""
    if not on(w):
        return "First say who your character is: their age, which must be 18 or more, and how they look."
    for a in tried:
        for who in (a.to, a.target):
            n = find(who)
            if n and not grown(n):
                return "No. That does not happen here."
        if not grown(find(a.to) or find(a.target)) and any(not grown(n) for n in w.present(awake=False)):
            return "No. That does not happen here."
        if a.advance in ("bare", "ask") and any(not grown(n) for n in w.present(awake=False)):
            return "Not with somebody that young in the room."
    return ""


def anywhere(w, ref):
    """Somebody by id or name, wherever they are: the player may be on the way to them."""
    ref = (ref or "").strip().lower()
    if ref.startswith("n") and ref[1:].isdigit():
        return w.one("SELECT * FROM npcs WHERE rowid=?", int(ref[1:]))
    return w.one("SELECT * FROM npcs WHERE id=? OR lower(name)=? OR lower(name) LIKE ? ORDER BY age LIMIT 1", ref, ref, ref + " %") if ref else None


def go_with(w, n, c):
    """They said yes. The door shuts, and time passes. (what is seen, note to the villager)"""
    from .sim import label, scheduled
    p, me = w.place(w.here), w.me["name"]
    if not (on(w) and grown(n) and asked(w, n) and willing(w, n)):
        return "", "That does not happen. Do not write that it does."
    if [x for x in w.present(awake=False) if x["id"] != n["id"]] or not p["indoor"] and p["kind"] in ("village", "town"):
        return "", "Not here, where others are or might come by. You may say so."
    if any(scheduled(x, w.minute + m)[0] == p["id"] for x in w.all("SELECT * FROM npcs WHERE id<>? AND doing<>'dead'", n["id"]) for m in range(0, 101, 20)):
        return "", "Somebody will be along here before long, so it cannot be here and now. You may say so."
    w.set("asked", None)
    w.x("UPDATE npcs SET held_until=? WHERE id=?", w.minute + 100, n["id"])
    c.pass_time(75)
    vectors.remember(w, n["id"], f"You went to bed with {me}, at {p['name']}.", "event")
    ids = [social.add_fact(w, f"{n['name']} and {me} have been to bed together.", 3, [n["id"]], [n["id"]])]
    about = [x for x in w.all("SELECT * FROM npcs WHERE place IN (SELECT value FROM json_each(?)) AND id<>? AND doing<>'dead' ORDER BY id", json.dumps(sorted(w.near(.3, p["id"]))), n["id"]) if grown(x) and not asleep(x)]
    r = rules.rng(w, "seen going in", w.turn, n["id"])
    if about and r.random() < .3:
        x = r.choice(about)
        text = f"{me} was seen going in with {n['name']}, and it was a good while before they came out."
        ids.append(social.add_fact(w, text, 1, [x["id"]], [n["id"]]))
        vectors.remember(w, x["id"], f"You saw it yourself: {text}", "event")
    w.set("grown_facts", w.get("grown_facts", []) + ids)
    w.set("affairs", w.get("affairs", []) + [dict(npc=n["id"], minute=w.minute, facts=ids)])
    return (f"{label(n)} goes with you, and the door is shut. It is well over an hour before it opens again.",
            f"You went with {me}. It is over and the time has passed. Say only what you would say now, afterwards. Not a word about the thing itself.")


def lain(w, nid):
    xs = [x["minute"] for x in w.get("affairs", []) if x["npc"] == nid]
    return len(xs), max(xs, default=0)


def known_affairs(w, nid):
    """What this person has heard or seen of the player and somebody else."""
    return [x for x in w.get("affairs", []) if x["npc"] != nid and any(w.val("SELECT 1 FROM fact_holders WHERE fact_id=? AND npc_id=?", f, nid) for f in x["facts"])]


def wronged(w, nid):
    """Whether this is the husband or wife of somebody the player has been to bed with, and knows it."""
    return any(partner(w, w.npc(nid))[1] == x["npc"] or partner(w, w.npc(x["npc"]))[1] == nid for x in known_affairs(w, nid))


def reckon(w):
    """A husband or wife who has found out thinks far worse of the player, once for each time."""
    done = w.get("reckoned", [])
    for x in w.get("affairs", []):
        p = partner(w, w.npc(x["npc"]))[1]
        if p and [p, x["minute"]] not in done and x in known_affairs(w, p):
            social.shift(w, p, "player", -3)
            done.append([p, x["minute"]])
            w.set("reckoned", done)


def begin_again(w):
    for k, v in dict(drawn={}, drew={}, asked=None, bared=None, offered=None, forward={}, affairs=[], reckoned=[], scars=[]).items():
        w.set(k, v)
