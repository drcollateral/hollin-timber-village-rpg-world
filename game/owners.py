"""Taking what is somebody else's. Whether anybody sees it is decided there and then; the owner finds out later, or never.

An entry in `missing` is a thing the player took from an owner who did not see it go. It lapses when the thing is back, or has been given to them."""
from . import feats, gear, manifest, rules, social, vectors
from .db import asleep

HERE = 720  # minutes either side of a loss in which having been seen about counts


def counts(w, it):
    """Whether this is somebody's, who would mind. The shop's own things are lent to anybody who works there."""
    n = w.npc(it["owner"]) if it["owner"] not in ("", "player", None) else None
    return n if n and n["doing"] != "dead" and not (n["id"] == "odrun" and w.get("shop_hand", True)) else None


def watchers(w):
    return [n for n in w.present() if not asleep(n)]


def took(w, it, got, sly, c):
    """The player has just taken something that is not theirs."""
    from .sim import label
    from . import regard
    n = counts(w, it)
    if not n or regard.lent(w, it):
        return
    eyes, seen = watchers(w), []
    there = any(x["id"] == n["id"] for x in eyes)
    if sly and eyes:
        r = c.roll("sly", "footing", 11 + min(5, len(eyes)) + (2 if there else 0), "Taking it unseen")
        seen = [] if r["ok"] else eyes
        c.unseen = r["ok"]
        if r["ok"]:
            feats.saw(w, c, "unseen", r, watchers=len(eyes), owner_there=there)
        c.fact("Nobody looks round." if r["ok"] else f"{label(eyes[0])} sees you do it.")
        if not r["ok"]:
            c.addressed.append(n["id"] if there else eyes[0]["id"])
            c.line(f"{w.me['name']} slips away {n['name']}'s {it['name']}, and is seen.")
    elif eyes:
        seen = eyes
    if there and seen:
        return  # it was done in front of the owner, who can speak for themselves
    fact = social.add_fact(w, f"{w.me['name']} took {n['name']}'s {it['name']} from {w.place(w.here)['name']}.", 0, [x["id"] for x in seen]) if seen else None
    w.set("missing", w.get("missing", []) + [dict(item=got, name=it["name"], owner=n["id"], place=w.here, minute=w.minute, fact=fact, noticed=False, told=False)])


def from_person(w, a, who, c):
    """Lifting something off somebody. Returns False if they have no such thing."""
    from .actions import into_hands
    from .sim import label, wake
    want = set(gear.words(a.target)) - {"a", "the", "their", "his", "her"}
    it = next((i for i in manifest.npc_items(w, who["id"]) if want and want <= set(gear.words(i["name"]))), None)
    if not it:
        return False
    out = asleep(who)
    if "hand" in it["slot"] and not out:
        c.fact(f"{label(who)} has it in hand. There is no taking that without a fight.")
        return True
    others = [n for n in watchers(w) if n["id"] != who["id"]]
    r = c.roll("lift", "footing", (10 if out else 15) + min(5, 2 * len(others)), f"Taking the {it['name']} unnoticed")
    c.pass_time(1)
    got = into_hands(w, it, 1) if r["ok"] else None
    if r["ok"] and not got:
        c.fact("You have no way to carry it.")
    elif got:
        c.unseen = True
        c.fact(f"You have {label(who)}'s {it['name']}, and nobody has noticed.")
        w.set("missing", w.get("missing", []) + [dict(item=got, name=it["name"], owner=who["id"], place=w.here, minute=w.minute, fact=None, noticed=False, told=False)])
    else:
        if out and not others:
            wake(w, who)
        c.addressed.append(who["id"] if not out or not others else others[0]["id"])
        c.fact(f"{label(who)} catches you at it." if not out or not others else f"{label(others[0])} sees you at it.")
        c.line(f"{w.me['name']} reaches for {who['name']}'s {it['name']}, and is caught at it.")
        social.shift(w, who["id"], "player", -2)
        social.add_fact(w, f"{w.me['name']} was caught trying to take {who['name']}'s {it['name']}.", 0, [n["id"] for n in watchers(w)])
    return True


def became(w, was, *now):
    """Something taken has been fitted into something else, or taken apart. Its owner may know it still."""
    out = []
    for m in w.get("missing", []):
        out += [dict(m, item=i) for i in now] if m["item"] == was else [m]
    w.set("missing", out)


def _gone(w, m):
    """The thing itself while it is still missing, or None."""
    it = w.one("SELECT * FROM items WHERE id=? AND qty>0", m["item"])
    if it and (it["holder_type"] == "npc" and it["holder_id"] == m["owner"] or it["holder_type"] == "place" and it["holder_id"] == m["place"]):
        return None
    return it or dict(id=m["item"], name=m["name"], holder_type="", owner="", slot="")


def hour(w):
    """Owners come to where a thing should be, and it is not there."""
    left = []
    for m in w.get("missing", []):
        n = w.npc(m["owner"])
        if not n or n["doing"] == "dead" or not _gone(w, m):
            continue
        left.append(m)
        me = w.me["name"]
        if not m["noticed"] and not asleep(n) and (n["place"] == m["place"] or w.minute - m["minute"] > 1440) and rules.rng(w, "misses", m["item"], w.minute // 60).random() < .3:
            m["noticed"] = True
            where = w.place(m["place"])["name"]
            about = w.val("SELECT 1 FROM witness x JOIN lines l ON l.id=x.line_id WHERE l.place=? AND l.speaker=? AND l.minute BETWEEN ? AND ? LIMIT 1", m["place"], me, m["minute"] - HERE, m["minute"] + HERE)
            some = _some(w, m)
            vectors.remember(w, n["id"], f"Your {m['name']} has gone from {where}.{some} You did not see who had it." + (f" {me} was about there that day, and so were others." if about else ""), "event")
            social.add_fact(w, f"{n['name']}'s {m['name']} has gone missing from {where}.", 0, [n["id"]])
            if about:
                social.shift(w, n["id"], "player", -.5)
        if m["fact"] and not m["told"] and w.val("SELECT 1 FROM fact_holders WHERE fact_id=? AND npc_id=?", m["fact"], n["id"]):
            _knows(w, m, n, f"You have been told it was {me} who took your {m['name']}.")
    if left != w.get("missing", []):
        w.set("missing", left)


def _some(w, m):
    """What was left for a thing that costs more. The owner picks it up when they find the thing gone."""
    if not m.get("left"):
        return ""
    w.x("UPDATE npcs SET coin=coin+? WHERE id=?", m["left"], m["owner"])
    return f" {rules.money(m['left'])} had been left in its place, and it costs {rules.money(m['due'])}."


def _knows(w, m, n, how):
    if not m["noticed"]:
        how += _some(w, m)
    m["told"] = m["noticed"] = True
    social.shift(w, n["id"], "player", round(-3 * (1 - m.get("left", 0) / m["due"]), 2) if m.get("due") else -3)
    vectors.remember(w, n["id"], how, "event")


def _shown(w, it, npc):
    return it["holder_type"] == "player" and (it["slot"] not in ("pack", "") or any((w.get(k) or {}).get("item") == it["id"] and (w.get(k) or {}).get("npc") == npc["id"] for k in ("shown", "for_sale")))


def recognise(w):
    """An owner who has the player in front of them, with the thing in plain sight, knows it."""
    all_ = w.get("missing", [])
    for m in all_:
        n = next((x for x in watchers(w) if x["id"] == m["owner"]), None)
        it = _gone(w, m) if n and not m["told"] else None
        if it and _shown(w, it, n):
            _knows(w, m, n, f"You saw {w.me['name']} with your {m['name']}" + (f", made into a {it['name']}" if it["name"] != m["name"] else "") + ". It is yours, and you know it.")
    if all_:
        w.set("missing", all_)


def lines(w, npc):
    """What goes into a villager's own prompt about things gone missing."""
    out = []
    for m in w.get("missing", []):
        it = _gone(w, m)
        if not it:
            continue
        if m["owner"] == npc["id"] and m["told"]:
            out.append(f"{w.me['name'] if npc['knows_player'] else 'The stranger'} has your {m['name']}, and you know it. You have not had it back.")
        elif m["owner"] == npc["id"] and m["noticed"]:
            out.append(f"Your {m['name']} has gone missing and you do not know who has it.")
        elif m["owner"] != npc["id"] and _shown(w, it, npc) and w.val("SELECT 1 FROM facts f JOIN fact_holders h ON h.fact_id=f.id WHERE h.npc_id=? AND f.text LIKE ?", npc["id"], f"{w.npc(m['owner'])['name']}'s {m['name']} has gone missing%"):
            out.append(f"That looks very like the {m['name']} that {w.npc(m['owner'])['name']} has lost.")
    return out
