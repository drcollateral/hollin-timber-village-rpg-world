"""Work somebody offers the player: who, what, how long and for what pay. It is kept from the moment it is offered, done where it was meant to be done, and paid as promised."""
import re

from . import craft, crafts, feats, gear, regard, rules, sim, social

LAPSE = 3 * 1440         # an offer nobody has begun on is forgotten after this long
DC, BADLY = 10, -5       # how hard ordinary hired work is, and by how much it must miss to be plainly badly done
SMALL = {"the", "a", "an", "of", "and", "some", "for", "from", "with", "work", "job", "chore", "hour"}


def standing(w):
    """Every offer that still holds, and all work done and not yet paid for."""
    return [j for j in w.get("jobs", []) if (n := w.npc(j["npc"])) and n["doing"] != "dead" and (j["done"] > 0 or w.minute - j["minute"] <= LAPSE)]


def finished(j):
    return j["done"] >= j["hours"] - .02


def _a(name):
    return name if re.match(r"(\d|a |an |the |some )", name) else ("an " if name[:1].lower() in "aeiou" else "a ") + name


def pay_words(j):
    L = ([rules.money(j["coin"])] if j["coin"] else []) + ([_a(j["label"])] if j["ref"] else [])
    return " and ".join(L) or "nothing but thanks"


def long(hours):
    m = max(5, round(hours * 12) * 5)
    return f"about {m} minutes" if m < 55 else "about an hour" if m < 75 else f"about {round(m / 30) / 2:g} hours"


def _place(w, name):
    want = name.strip().lower().removeprefix("the ")
    near = w.near(1, w.here)
    return next((p["id"] for p in w.all("SELECT id,name FROM places WHERE known=1 ORDER BY id") if want and p["id"] in near and p["name"].lower().removeprefix("the ") == want), w.here)


def offer(w, npc, job, goods):
    """A person offers the player work. Only what they really have can be promised. Returns (visible line, note for them)."""
    work = " ".join(re.sub(r"[^A-Za-z' ,-]", "", job.work).split())[:80].rstrip(" ,")
    if not work or npc["id"] == "odrun" and w.get("shop_hand", True):
        return "", "That is no offer of work they could take up. Do not write that you made one."
    mine = next((j for j in standing(w) if j["npc"] == npc["id"]), None)
    if mine and mine["done"] > 0:
        return "", f"The work you gave them before ({mine['work']}) is not settled yet. Make no new offer now."
    ref, short = job.goods.strip() if job.goods.strip() in goods and not job.goods.startswith("fit:") else "", []
    if job.goods.strip() and not ref:
        short.append("You have no such goods to give, so do not promise any.")
    promised = sum(j["coin"] for j in standing(w) if j["npc"] == npc["id"] and j is not mine)
    coin = max(0, min(round(job.coin), int(npc["coin"] - promised)))
    if coin < round(job.coin):
        short.append(f"You have not that much coin: {rules.money(coin)} is all you can offer.")
    j = dict(id=w.get("job_n", 0) + 1, npc=npc["id"], work=work, hours=round(max(.25, min(job.hours, 10)), 2), skill=job.skill, coin=coin, ref=ref,
             label=goods[ref].split(", usually")[0] if ref else "", place=_place(w, job.where), minute=w.minute, done=0, went=0)
    w.set("job_n", j["id"])
    w.set("jobs", [x for x in standing(w) if x is not mine and x["npc"] != npc["id"]] + [j])
    at = "" if j["place"] == w.here else f", at {w.place(j['place'])['name']}"
    said = f"{j['work']}{at}, {long(j['hours'])}, for {pay_words(j)}"
    return f"{sim.label(npc)} has work to offer: {said}.", " ".join([f"You are offering them this work: {said}. Say what it is and what you give for it. You pay when it is done, not before.", *short])


def meant(w, a):
    """The offered work the player means by a work act, if any."""
    L = standing(w)
    if re.fullmatch(r"h\d+", a.target or ""):
        return next((j for j in L if j["id"] == int(a.target[1:]) and not finished(j)), None)
    here = [j for j in L if j["place"] == w.here and not finished(j)]
    said = set(gear.words(a.detail)) - SMALL
    if a.target:
        return None
    if not said:
        return here[-1] if here else None
    return next((j for j in reversed(here) if 2 * len(said & set(gear.words(j["work"]))) >= len(said)), None)


def do(w, a, j, c):
    """Some or all of a piece of hired work."""
    n = w.npc(j["npc"])
    if j["place"] != w.here:
        c.fact(f"The work for {sim.label(n)} ({j['work']}) is at {w.place(j['place'])['name']}.")
        return
    left = (j["hours"] - j["done"]) * 60
    before = c.minutes
    c.pass_time(int(max(5, min(a.minutes or left, left) + .5)), "work")
    spent = min(left, c.minutes - before) / 60
    if c.seen.cut in ("dead", "rescued"):
        return
    r = c.roll("hired", j["skill"], DC, j["work"].capitalize(), verdict=False)
    if j["skill"] in crafts.ALL:
        craft.bench_hours(w, spent, DC, c, r, j["skill"])
    j["went"] = round(j["went"] + r["margin"] * spent / j["hours"], 3)
    j["done"] = round(j["done"] + spent, 3)
    w.set("jobs", [j if x["id"] == j["id"] else x for x in standing(w)])
    if not finished(j):
        c.fact(f"You put in {long(spent)} at the work for {sim.label(n)} ({j['work']}). There is {long(j['hours'] - j['done'])} of it left.")
        return
    c.fact(f"The work for {sim.label(n)} is done: {j['work']}. It is done {'badly' if j['went'] <= BADLY else 'very well' if j['went'] >= 5 else 'well enough'}.")
    social.shift(w, n["id"], "player", -.25 if j["went"] <= BADLY else .5)
    if j["went"] > BADLY and not j["coin"] and not j["ref"]:  # done for nothing
        regard.turn_done(w, n["id"], -1)
    if j["skill"] == "labour":
        feats.saw(w, c, "hired", hours=j["hours"], went=j["went"])


def settle(w, c):
    """Whoever has had their work done pays for it the moment they and the player are in one place, with both awake."""
    from . import actions
    here, left = {n["id"] for n in w.present()}, []
    for j in standing(w):
        if not finished(j) or j["npc"] not in here:
            left.append(j)
            continue
        n, name = w.npc(j["npc"]), sim.label(w.npc(j["npc"]))
        if j["went"] <= BADLY and not j.get("cut"):  # half the coin, and the goods all the same
            j.update(coin=(j["coin"] + 1) // 2, cut=True)
        got = []
        coin = min(j["coin"], int(n["coin"]))
        if coin:
            me = w.me
            me["coin"] += coin
            w.set("player", me)
            w.x("UPDATE npcs SET coin=coin-? WHERE id=?", coin, n["id"])
            j["coin"] -= coin
            got.append(rules.money(coin))
        if j["ref"]:
            thing = actions._hand_over(w, n, j["ref"], c)
            if thing:
                got.append(_a(thing))
                j["ref"] = ""
        owed = j["coin"] or j["ref"]
        if got:
            less = " It is less than was promised, because the work was badly done." if j.get("cut") else ""
            c.fact(f"{name} pays you for the work ({j['work']}): {' and '.join(got)}.{less}" + (f" {name} still owes you {pay_words(j)}." if owed else ""))
            c.line(f"{name} pays {w.me['name']} {' and '.join(got)} for the work.")
            w.set("paid", dict(npc=n["id"], turn=w.turn, what=" and ".join(got), badly=bool(j.get("cut"))))
            c.addressed.append(n["id"])
        if owed:
            left.append(j)
    w.set("jobs", left)


def view(w):
    """For the referee: the work the player has been offered, by id."""
    out = []
    for j in standing(w):
        who = sim.label(w.npc(j["npc"]))
        if finished(j):
            out.append(f"{who} still owes the player {pay_words(j)} for work done; it is paid when they meet.")
        else:
            out.append(f"h{j['id']} = work offered by {who}: {j['work']}, {long(j['hours'] - j['done'])} {'left' if j['done'] else 'in all'}, at {w.place(j['place'])['name']}, for {pay_words(j)}")
    return out


def lines(w, npc):
    """For the person who offered it."""
    L = []
    for j in standing(w):
        if j["npc"] == npc["id"]:
            L.append(f"You owe them {pay_words(j)} for work they did ({j['work']}), and will pay it when you can." if finished(j) else
                     f"You have offered them work: {j['work']}, for {pay_words(j)}. {'They have begun on it.' if j['done'] else 'They have not begun.'} You pay when it is done, and not before, so do not hand over any of it now.")
    p = w.get("paid") or {}
    if p.get("npc") == npc["id"] and w.turn - p["turn"] <= 1:
        L.append(f"You have already paid them for the work they did: {p['what']}{', less than you promised, because it was badly done' if p['badly'] else ''}. It is settled. Do not pay again.")
    if npc["id"] != "odrun" or not w.get("shop_hand", True):
        L.append("If you want them to do a piece of work for you, paid or not, or agree to give them some, use offer_work and fill in job. Offer only coin from your purse, or one thing from the list above. An hour of common work is worth about 5 copper.")
    return L
