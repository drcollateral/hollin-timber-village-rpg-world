"""Standing terms. Time advances through wares.hour, never through reading a prompt."""
import re

from . import rules, water
from .db import asleep


def current(w):
    ledger = w.get("agreements", {})
    life = w.get("life_start", 0)
    if ledger.get("life") != life:
        return dict(life=life, loans=[], rounds=[], visits=[])
    return ledger


def goods(w, who):
    return w.all("SELECT * FROM prices WHERE seller=? AND kind='drink'", who)


def tariff(w, pid, start, rain, normal, maximum, wage=5):
    """Terms are per price row. An explicit cap still binds if labour costs rise."""
    if not 0 < rain <= normal <= maximum or wage <= 0:
        raise ValueError("Invalid water terms")
    w.set("water_terms", {**w.get("water_terms", {}), pid: dict(
        start=start, rain=rain, normal=normal, maximum=maximum, wage=wage, wet_until=0)})


def prices(w):
    terms, sky = w.get("water_terms", {}), w.get("weather")
    for pid, t in terms.items():
        if sky["rain"] == 3 and rules.temperature(w, w.minute, sky) >= 1:
            t["wet_until"] = w.minute + 1440
            w.set("water_terms", terms)
        if w.minute < t["start"]:
            continue
        rate = t["normal"]
        if w.minute < t["wet_until"]:
            rate = t["rain"]
        elif sky["dry_hours"] >= 7 * 24:
            rate = t["maximum"]
        price = min(t["maximum"], max(1, round(rate * t["wage"] / 5)))
        w.x("UPDATE prices SET copper=? WHERE id=? AND kind='drink'", price, pid)


def refill(w, p, jar, free=False):
    """One measure at most. Preserve the seller's daily sales across water.stock."""
    if not jar or not p or p["stock"] < 1 or not water.is_sold(p):
        return False
    amount = min(water.holds(jar) - jar["litres"], water._measure(w, p))
    cost = 0 if free else p["copper"]
    me = w.me
    if (amount <= .1 or not water.fresh(jar) or jar["qty"] != 1 or cost < 0 or me["coin"] < cost
            or jar["holder_type"] != "player" or jar["owner"] not in ("player", p["seller"])
            or w.val("SELECT 1 FROM items WHERE inside=? AND qty>0", jar["id"])):
        return False
    if not w.x("UPDATE prices SET stock=stock-1 WHERE id=? AND stock>=1", p["id"]).rowcount:
        return False
    water.mix(w, jar, amount)
    me["coin"] -= cost
    w.set("player", me)
    w.x("UPDATE npcs SET coin=coin+? WHERE id=?", cost, p["seller"])
    day = rules.day(w.minute)
    supply = w.get("supply", {})
    for area in supply.values():
        for x in area.get("sells", []):
            if x["price"] == p["id"]:
                last, count = x.get("bought", [-1, 0])
                x["bought"] = [day, 1 + (count if last == day else 0)]
                w.set("supply", supply)
    return True


def agree(w, n, text):
    from . import actions, promises
    who, book = n["id"], current(w)
    refuse = ("", "No arrangement was made. Do not claim otherwise.")
    if asleep(n) or n["place"] != w.here or n["doing"] == "gone":
        return refuse
    if m := re.fullmatch(r"lend i([0-9]{1,12}) ([0-9]{1,3})", text):
        iid, hours = map(int, m.groups())
        it = next((i for i in promises._stock(w, who, w.get("orders", []))
                   if i["id"] == iid and i["qty"] == 1 and i["kind"] in ("tool", "clothing", "container")), None)
        if not it or not 1 <= hours <= 720 or not actions.into_hands(w, it):
            return refuse
        due = w.minute + 60 * hours
        book["loans"].append(dict(npc=who, item=iid, due=due))
        said = f"The {it['name']} is on loan to you until {rules.stamp(w, due)}."
    elif m := re.fullmatch(r"daily p:([\w-]+)", text):
        p = next((p for p in goods(w, who) if p["id"] == m[1] and water.is_sold(p)), None)
        if not p or any(r["npc"] == who for r in book["rounds"]):
            return refuse
        book["rounds"].append(dict(npc=who, price=p["id"], last=rules.day(w.minute)))
        said = "From tomorrow, one daily refill of your own empty jar when you meet, at the going rate."
    elif m := re.fullmatch(r"meet ([0-9]{1,3})", text):
        hours = int(m[1])
        if not 1 <= hours <= 720 or any(v["npc"] == who for v in book["visits"]):
            return refuse
        due = (w.minute + 59) // 60 * 60 + hours * 60
        book["visits"].append(dict(npc=who, place=w.here, due=due))
        said = f"You agree to meet here at {rules.stamp(w, due)}."
    elif text == "stop daily" and any(r["npc"] == who for r in book["rounds"]):
        book["rounds"] = [r for r in book["rounds"] if r["npc"] != who]
        said = "Your standing water order ends."
    else:
        return refuse
    w.set("agreements", book)
    return said, "Agreed. The player's terms follow. " + said


def available(w, n, place):
    # wares.hour runs just before move_people. A carrier may finish a trip
    # at precisely the boundary at which the appointment begins.
    if n and n["place"] == water.AWAY and n["held_until"] <= w.minute and n["id"] in water.carriers(w):
        from . import sim
        if not water.errand(w, n, w.minute):
            dest, task, _ = sim.scheduled(n, w.minute)
            n = {**n, "place": dest, "doing": task}
    return (n and n["doing"] != "gone" and not asleep(n) and n["place"] in w.near(1, place)
            and (n["held_until"] <= w.minute or n["place"] == place))


def attend(w, who, place, until, why):
    w.x("UPDATE npcs SET place=?,doing=?,held_until=max(held_until,?) WHERE id=?", place, why, until, who)


def _visits(w, book):
    for v in book["visits"][:]:
        if w.minute < v["due"]:
            continue
        book["visits"].remove(v)
        if w.minute < v["due"] + 60 and available(w, w.npc(v["npc"]), v["place"]):
            attend(w, v["npc"], v["place"], v["due"] + 60, "waiting for an agreed meeting")


def _rounds(w, book):
    if w.get("asleep"):
        return
    day = rules.day(w.minute)
    for r in book["rounds"]:
        n = w.npc(r["npc"])
        if day <= r["last"] or not n or n["place"] != w.here or asleep(n):
            continue
        p = w.one("SELECT * FROM prices WHERE id=? AND seller=?", r["price"], n["id"])
        jar = next((i for i in water.own(w) if i["owner"] == "player" and i["holder_type"] == "player"
                    and not i["litres"] and water._noun(i) == "jar"), None)
        if refill(w, p, jar):
            r.update(last=day, paid=p["copper"], minute=w.minute)


def hour(w):
    prices(w)
    if not w.get("agreements") or w.get("dead"):
        return
    book = current(w)
    if book.get("fitting"):
        _appointment(w, book["fitting"])
    if book.get("evening"):
        _evening(w, book["evening"])
    _visits(w, book)
    _rounds(w, book)
    book["loans"] = [l for l in book["loans"] if w.val(
        "SELECT 1 FROM items WHERE id=? AND qty>0 AND NOT (holder_type='npc' AND holder_id=?)",
        l["item"], l["npc"])]
    w.set("agreements", book)


def lines(w, n=None):
    book = current(w)
    result = []
    if n:
        result.append("Speak to what was said first. Let your trade, day and opinion show in the particulars. "
                      "Allow a reply. No checklist, speech or tidy moral. Never invent possessions or relatives.")
        result.append("Only for an explicit agreement with the player use take_order with zero copper and "
                      "deed_ref 'promise lend iID HOURS' for a single tool or garment you actually lend now, "
                      "or 'promise meet HOURS' to meet here again at the next full hour plus HOURS (1 to 720).")
        for p in goods(w, n["id"]):
            if water.is_sold(p):
                result.append(f"For an expressly agreed daily paid refill of their own empty jar on meeting you, "
                              f"use take_order, zero copper, 'promise daily p:{p['id']}'. Cancel with 'promise stop daily'.")
    a = book.get("fitting")
    if a and (not n or n["id"] in (a["maker"], a["job"]["npc"])):
        result.append(f"Fitting appointment at {rules.stamp(w, a['start'])}. Status {a['state']}.")
    for loan in book["loans"]:
        if n and n["id"] != loan["npc"]:
            continue
        it = w.one("SELECT * FROM items WHERE id=? AND qty>0", loan["item"])
        if it and not (it["holder_type"] == "npc" and it["holder_id"] == loan["npc"]):
            due = rules.stamp(w, loan["due"]) if loan.get("due") else loan["condition"]
            result.append(f"The player borrowed {it['name']} from {w.npc(loan['npc'])['name'] if w.npc(loan['npc'])['known_name'] else 'its owner'}. Return due {due}.")
    for v in book["visits"]:
        if not n or n["id"] == v["npc"]:
            result.append(f"Agreed meeting at {w.place(v['place'])['name']} at {rules.stamp(w, v['due'])}.")
    for r in book["rounds"]:
        if not n or n["id"] == r["npc"]:
            result.append("Standing order for a daily paid refill on meeting the carrier with an empty jar.")
            if w.minute - r.get("minute", -10000) < 60:
                result.append(f"Jar already refilled for {rules.money(r['paid'])} at {rules.clock(r['minute'])}.")
    return result


def _evening(w, v):
    from . import fires
    day = rules.day(w.minute)
    if (rules.tod(w.minute) < 1200 or v.get("tried") == day or w.get("asleep")
            or w.here != v["place"] or not available(w, w.npc(v["npc"]), w.here)):
        return
    stoves = w.all("SELECT * FROM items WHERE holder_type='place' AND holder_id=? AND qty>0", w.here)
    if not any(fires.is_hearth(i) and fires.lit(i) and w.get("fires", {}).get(str(i["id"]), 0) > w.minute for i in stoves):
        return
    v["tried"] = day
    rng = rules.rng(w, "evening visit", v["npc"], day)
    if rng.randint(1, 10) + rng.randint(1, 10) >= (13 if rules.is_rest(w.minute - 1440) else 16):
        attend(w, v["npc"], w.here, w.minute + 60, "stopping by for a visit")


def _appointment(w, a):
    """Only expose the hired job while both parties can attend."""
    now, jobs = w.minute, w.get("jobs", [])
    if a["state"] in ("done", "missed") or now < a["start"]:
        return
    job = a["job"]
    if now >= a["end"]:
        w.set("jobs", [j for j in jobs if j["id"] != job["id"] or j["done"] >= j["hours"] - .02])
        a["state"] = "missed"
        return
    if a["state"] == "open" or now + 60 > a["end"]:
        return
    buyer, maker = w.npc(job["npc"]), w.npc(a["maker"])
    if not all(available(w, n, job["place"]) for n in (buyer, maker)):
        return
    if buyer["coin"] < job["coin"] + a["cost"] or not w.val(
            "SELECT 1 FROM prices WHERE seller=? AND id=? AND stock>=1", maker["id"], a["stock"]):
        return
    for n in (buyer, maker):
        attend(w, n["id"], job["place"], a["end"] + 60, "waiting for the fitting")
    w.set("jobs", jobs + [job])
    a["state"] = "open"


def hired(w, c):
    """Handle the completed labour event before the ordinary wages settle."""
    from . import jobs
    book = current(w)
    a = book.get("fitting")
    if not a or a["state"] != "open":
        return
    job = next((j for j in w.get("jobs", []) if j["id"] == a["job"]["id"] and jobs.finished(j)), None)
    if not job:
        return
    buyer, maker = w.npc(job["npc"]), w.npc(a["maker"])
    p = w.one("SELECT * FROM prices WHERE id=? AND seller=?", a["stock"], maker["id"])
    if (not p or p["stock"] < 1 or buyer["coin"] < a["cost"] + job["coin"]
            or any(n["place"] != w.here or asleep(n) for n in (buyer, maker))):
        c.fact("The labour is done, but the fitting could not be completed.")
        a["state"] = "missed"
        w.set("agreements", book)
        return
    w.x("UPDATE prices SET stock=stock-1 WHERE id=?", p["id"])
    w.x("UPDATE npcs SET coin=coin-? WHERE id=?", a["cost"], buyer["id"])
    w.x("UPDATE npcs SET coin=coin+? WHERE id=?", a["cost"], maker["id"])
    a["state"] = "done"
    w.set("fitted_stock", w.get("fitted_stock", []) + [dict(owner=buyer["id"], stock=p["id"], minute=w.minute)])
    c.fact(f"The {p['name']} is fitted and the maker receives {rules.money(a['cost'])}.")
    jar = w.one("SELECT * FROM items WHERE id=? AND owner=? AND holder_type='player'", a["jar"], buyer["id"])
    if jar:
        if jar["slot"] in ("right hand", "left hand"):
            w.x("UPDATE items SET slot='back',notes=notes||' (sling)' WHERE id=? AND NOT EXISTS "
                "(SELECT 1 FROM items WHERE holder_type='player' AND slot='back' AND qty>0)", jar["id"])
            if w.val("SELECT slot FROM items WHERE id=?", jar["id"]) == "back":
                c.fact("The jar hangs on a sling, leaving your hand free.")
        drink = w.one("SELECT * FROM prices WHERE id=? AND seller=?", a["water"], buyer["id"])
        if refill(w, drink, jar, free=True):
            c.fact("Your borrowed jar is topped up free of charge.")
            a["filled"] = True
    w.set("agreements", book)
