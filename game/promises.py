"""One-off promises to the current player, saved alongside their other orders.

The existing take_order deed carries a reference and a delay in hours. Only
a real item or a recipe the maker knows qualifies. The normal buy action collects it.
"""
import json
import math
import re

from . import craft, parts, rules, workshops
from .db import asleep


def _goods(w, who):
    # A promise follows the person, so only their own portable goods count.
    return w.all("""SELECT * FROM items WHERE owner=? AND holder_type='npc'
                    AND holder_id=? AND qty>0 AND inside=0 AND kind<>'fixture'
                    AND NOT EXISTS (SELECT 1 FROM items child WHERE child.inside=items.id AND child.qty>0)
                    ORDER BY id""", who, who)


def _eligible(w, n, rec):
    return (rec and rec["hours"] > 0 and json.loads(rec["materials"])
            and not rec["id"].startswith("fit-") and craft.can_teach(w, n, rec))


def _recipe(w, n, rid):
    rec = w.one("SELECT * FROM recipes WHERE id=?", rid)
    return rec if _eligible(w, n, rec) else None


def _pick(rec, goods):
    """Plan before consuming anything. One unit cannot pay for two tags."""
    tools = set(json.loads(rec["tools"]))
    picked = {}
    for i in goods:
        if i["cond"] > 0:
            tools.difference_update(json.loads(i["tags"]))
    if tools:
        return None
    for tag, need in json.loads(rec["materials"]).items():
        for i in goods:
            if (i["kind"] != "material" or i["litres"] or i["cond"] <= 0
                    or tag not in json.loads(i["tags"])):
                continue
            used = picked.get(i["id"], 0)
            count = min(need, i["qty"] - used)
            if count:
                picked[i["id"]] = used + count
                need -= count
            if not need:
                break
        if need:
            return None
    return picked or None


def _stock(w, who, orders):
    held = {o.get("pickup") for o in orders}
    held.update(row["ref"] for row in w.all("SELECT ref FROM offers WHERE npc_id=? AND open=1", who))
    return [i for i in _goods(w, who) if f"i{i['id']}" not in held]


def agree(w, n, text, price):
    if text.startswith(("promise lend ", "promise meet ", "promise daily ", "promise stop ")) and price == 0:
        from . import agreements
        return agreements.agree(w, n, text[8:])
    match = re.fullmatch(r"promise (i[0-9]{1,12}|[prm]:[\w-]+) ([0-9]{1,3})", text)
    if asleep(n) or n["doing"] == "gone" or not match or not 0 <= price <= 24000 or not 1 <= int(match[2]) <= 720:
        return "", "No date or terms agreed. Do not promise anything."
    ref, hours = match[1], int(match[2])
    who = n["id"]
    orders = w.get("orders", [])
    goods = _stock(w, who, orders)
    due = (w.minute + 59) // 60 * 60 + hours * 60
    o = dict(npc=who, pickup=ref, copper=price, ready=due, since=w.minute)
    if ref.startswith("p:"):
        p = workshops.shelf(w, n).get(ref[2:])
        iid = workshops.set_aside(w, n, p) if p else None
        if not iid:
            return "", "You have no such stock to set aside."
        o.update(thing=p["name"], pickup=f"i{iid}")
    elif ref.startswith("i"):
        it = next((i for i in goods if f"i{i['id']}" == ref and i["qty"] == 1), None)
        if not it:
            return "", "You cannot promise that item. Do not agree."
        o["thing"] = it["name"]
    else:
        local = workshops.trades(n).get(ref[2:]) if ref.startswith("m:") else None
        rec = _recipe(w, n, ref[2:]) if ref.startswith("r:") else None
        if not local and (not rec or not _pick(rec, goods)):
            return "", "You lack the means to make that. Do not agree."
        if any(p["npc"] == who and p.get("work", 0) for p in orders):
            return "", "Finish the work you have promised first."
        work = local[4] if local else math.ceil(rec["hours"])
        if work > hours:
            return "", "That would take longer. No promise was made."
        o.update(thing=local[1] if local else rec["output"], work=work, last=math.ceil(w.minute / 60))
    w.set("orders", orders + [o])
    terms = f"{o['thing']} from {rules.stamp(w, due)}, " + (f"{rules.money(price)} on collection" if price else "nothing to pay")
    if ref.startswith("m:") and not workshops.inputs(local, goods):
        terms += ". Work must wait for supplies or tools and may be late"
    return f"You agree on the {terms}.", f"You promised the {terms}. They must collect it from you in person."


def hour(w):
    orders = w.get("orders", [])
    if not any("pickup" in o for o in orders):
        return
    keep = []
    for o in orders:
        if "pickup" not in o:
            keep.append(o)
            continue
        who = o["npc"]
        n = w.npc(who)
        if not n or n["doing"] == "dead":
            continue
        if n["doing"] == "gone" or not n["place"]:
            keep.append(o)
            continue
        if o["pickup"].startswith("i"):
            current = w.one("SELECT owner,qty FROM items WHERE id=?", int(o["pickup"][1:]))
            if not current or not current["qty"] or current["owner"] != who:
                continue  # Already handed over, destroyed or otherwise lost.
        keep.append(o)
        if asleep(n):
            continue
        if o.get("work"):
            tick = w.minute // 60
            if tick <= o["last"]:
                continue
            o["last"] = tick
            ref = o["pickup"]
            local = workshops.trades(n).get(ref[2:]) if ref.startswith("m:") else None
            rec = _recipe(w, n, ref[2:]) if ref.startswith("r:") else None
            goods = _stock(w, who, orders)
            picked = workshops.inputs(local, goods) if local else _pick(rec, goods) if rec else None
            if not picked:
                continue
            o["work"] -= 1
            if o["work"]:
                continue
            for iid, qty in picked.items():
                w.x("UPDATE items SET qty=qty-? WHERE id=?", qty, iid)
            if local:
                iid = workshops.make(w, n, o, local)
            else:
                rng = rules.rng(w, "promise", who, o["since"], o["pickup"])
                level = craft.hand(w, n) or 0
                t, made = craft.others_piece(w, rng, level, o["thing"], rec["dc"])
                iid = parts.turn_out(w, o["thing"], t, made, n["name"] if n["known_name"] else "a stranger",
                                     ("npc", who), who, o["copper"])
            o["pickup"] = f"i{iid}"
        if w.minute < o["ready"]:
            continue
        it = next((i for i in _goods(w, who) if f"i{i['id']}" == o["pickup"] and i["qty"] == 1), None)
        if not it:
            continue
        w.x("UPDATE offers SET open=0 WHERE npc_id=? AND ref=?", who, o["pickup"])
        w.x("INSERT INTO offers(npc_id,ref,label,copper,minute) VALUES(?,?,?,?,?)",
            who, o["pickup"], it["name"], o["copper"], w.minute)
        keep.pop()
    w.set("orders", keep)


def lines(w, n):
    who = n["id"]
    orders = w.get("orders", [])
    lines = []
    for o in orders:
        if o["npc"] == who and "pickup" in o:
            lines.append(f"You owe them {o['thing']} from {rules.stamp(w, o['ready'])}. "
                         "Still pending. Do not give or sell it separately or agree twice.")
    for row in w.all("SELECT label,copper FROM offers WHERE npc_id=? AND open=1 AND ref GLOB 'i[0-9]*'", who):
        lines.append(f"Already offered for collection: {row['label']} for {rules.money(row['copper'])}. Do not offer it twice.")
    goods = _stock(w, who, orders)
    refs = [f"i{i['id']} = {i['name']}" for i in goods if i["qty"] == 1]
    refs += [f"p:{pid} = set aside {p['name']}" for pid, p in workshops.shelf(w, n).items()]
    for key, row in workshops.trades(n).items():
        needs = ", ".join(f"{v} x {k}" for k, v in row[6].items())
        tool = " and a carving knife" if row[7] else ""
        status = "ready to start" if workshops.inputs(row, goods) else "must wait for supplies"
        refs.append(f"m:{key} = make {row[1]} ({row[4]} hours, needs {needs}{tool}, {status})")
    if any(i["kind"] == "material" for i in goods):
        for rec in w.all("SELECT * FROM recipes ORDER BY id"):
            if _eligible(w, n, rec) and _pick(rec, goods):
                refs.append(f"r:{rec['id']} = make {rec['output']} ({math.ceil(rec['hours'])} waking hours)")
    if refs:
        lines.append("Only when agreeing directly with the player on a later pickup, use take_order "
                     "with deed_ref 'promise REF HOURS' (whole hours from now, 1 to 720, rounded up to the hour) "
                     "and deed_copper the balance due, zero if already paid or a gift. Use separate terms for loans and daily refills. "
                     "Choose REF from " + ", ".join(refs))
    return lines
