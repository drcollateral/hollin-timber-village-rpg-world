"""Local trades can take orders even without a village teaching recipe."""
import json
from . import craft, parts, rules

# A maker can accept the job before supplies arrive. Work waits for them.
# (trade, output, kind, material, hours, difficulty, inputs, tool names/tags)
TRADES = {
    "glue": ("goggle carver", "egg cup of flamingo glue", "material", "glue", 2, 10,
             {"pair of flamingo feet": 3}, ()),
    "goggles": ("goggle carver", "slotted goggles", "clothing", "wood", 3, 14,
                {"wood": 1}, ("carve", "knife")),
    "rafts": ("maker of llama foot rafts", "set of llama foot rafts", "part", "wood", 4, 14,
              {"wood": 4, "rope": 1}, ("carve", "knife")),
}


def trades(n):
    return {k: row for k, row in TRADES.items() if row[0] in n["trade"].lower()}


def inputs(row, goods):
    *_, needs, tools = row
    if tools and not any(i["cond"] > 0 and i["kind"] == "tool" and
                         set(tools).intersection(json.loads(i["tags"]) + i["name"].lower().split())
                         for i in goods):
        return None
    picked = {}
    for tag, need in needs.items():
        for i in goods:
            if i["kind"] != "material" or i["cond"] <= 0 or i["litres"]:
                continue
            if tag not in (i["name"].lower(), i["material"], *json.loads(i["tags"])):
                continue
            used = picked.get(i["id"], 0)
            take = min(need, i["qty"] - used)
            if take:
                picked[i["id"]] = used + take
                need -= take
            if not need:
                break
        if need:
            return None
    return picked


def make(w, n, order, row):
    _, name, kind, material, _, dc, *_ = row
    level = craft.hand(w, n)
    if level is None:
        level = craft._level(w, n, "their own")
    rng = rules.rng(w, "workshop", n["id"], order["since"], name)
    tier, made = craft.others_piece(w, rng, level, name, dc)
    maker = n["name"] if n["known_name"] else "a stranger"
    iid = parts.turn_out(w, name, tier, made, maker, ("npc", n["id"]), n["id"],
                         order["copper"], material=material)
    w.x("UPDATE items SET kind=?,tags=? WHERE id=?", kind, json.dumps([material]), iid)
    return iid


def shelf(w, n):
    from . import wares, water
    return {p["id"]: p for p in wares.at(w, n["place"]) if p["seller"] == n["id"]
            and p["stock"] >= 1 and p["kind"] != "service" and not water.is_sold(p)}


def set_aside(w, n, p):
    """Convert a single unit to a physical item now. No second withdrawal at pickup."""
    from . import actions
    if not w.x("UPDATE prices SET stock=stock-1 WHERE id=? AND seller=? AND stock>=1",
               p["id"], n["id"]).rowcount:
        return None
    return actions.make_item(w, p["name"], p["kind"], json.loads(p["tags"]), "npc",
                             n["id"], "pack", p["material"], owner=n["id"])
