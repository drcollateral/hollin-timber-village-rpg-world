"""Build a fresh world.db from the packed seed. The seed is compressed so that nobody trips over a spoiler in a text editor."""
import json
import secrets
import zlib

from . import carry, config, parts, shop, sim, social
from .db import SCHEMA, World

J = json.dumps


def load_seed():
    return json.loads(zlib.decompress(config.SEED_FILE.read_bytes()))


def build(path=None, seed_value=None):
    path = path or config.WORLD_DB
    if path.exists():
        raise FileExistsError(path)
    tmp = path.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    try:
        _fill(World(tmp), load_seed(), seed_value or secrets.token_hex(8))
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _fill(w, s, seed_value):
    w.con.executescript(SCHEMA)
    w.begin()
    c = s["config"]
    w.set("seed", seed_value)
    w.set("start_month", c["start_month"]); w.set("start_dom", c["start_dom"])
    w.set("minute", c["start_minute"]); w.set("turn", 0); w.set("place", "loft"); w.set("asleep", False)
    w.set("weather", dict(cloud=1, blow=2, wind=1, rain=0, offset=0, dry_hours=60))
    w.set("almanac", s["almanac"]); w.set("begun", False)
    w.set("player", dict(name="Clev", pronouns="she/her", coin=c["coin"], hunger=35, thirst=15, fatigue=8, cold=0, exposure=0, stage=-1, fog_mod=0,
                         skills=dict(woodwork=2, timber=1, fieldcraft=1, labour=1, notice=1, footing=0)))
    for p in s["places"]:
        w.x("INSERT INTO places VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", p["id"], p["name"], p["kind"], p["x"], p["y"], p["vx"], p["vy"], p["known"],
            int(bool(p["known"])), p["indoor"], J(p["tags"]), p["desc"], J(p["details"]))
    for l in s["links"]:
        w.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES(?,?,?,?,?,?,?,?)", l["a"], l["b"], l["minutes"], l["kind"], l["known"], l["hidden_dc"], l["ab"], l["ba"])
    for n in s["npcs"]:
        w.x("INSERT INTO npcs(id,name,age,pronouns,trade,roles,home,look,epithet,persona,voice,wants,private,bounds,sched,rest_sched,variants,talk,is_local,known_name,knows_player,coin) VALUES(" + ",".join("?" * 22) + ")",
            n["id"], n["name"], n["age"], n["pronouns"], n["trade"], J(n["roles"]), n["home"], n["look"], n["epithet"], n["persona"], n["voice"], n["wants"],
            J(n["private"]), n["bounds"], n["sched"], n["rest"], J(n["variants"]), n["talk"], n["local"], n["local"], n["local"], 240 if n["local"] else 600)
        for q in n["secrets"]:
            w.x("INSERT INTO secrets(npc_id,text,sens) VALUES(?,?,?)", n["id"], q["text"], q["sens"])
        for i in n["items"]:
            sl = i["slot"]
            if sl in ("belt", "worn", "pack", "right hand", "left hand"):
                ht, hid = "npc", n["id"]
            elif sl == "home":
                ht, hid, sl = "place", n["home"], ""
            else:
                ht, hid, sl = "place", sl, ""
            # things kept at home are out of sight unless somebody goes looking
            hidden = 1 if i["hidden"] or i["slot"] == "home" else 0
            w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,rest_type,rest_id,rest_slot,owner,material,notes,hidden) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                i["name"], "tool", "[]", ht, hid, sl, ht, hid, sl, n["id"], i["material"], i["notes"], hidden)
        for m in n["memories"]:
            w.x("INSERT INTO memories(npc_id,minute,kind,text) VALUES(?,0,'past',?)", n["id"], m)
    for i in s["items"]:
        owner = "odrun" if i["holder_id"] == "shop" else "player" if i["holder_type"] == "player" or i["holder_id"] == "loft" else ""
        w.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,qty,notes,hidden) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            i["name"], i["kind"], J(i["tags"]), i["holder_type"], i["holder_id"], i["slot"], owner, i["material"], i["qty"], i["notes"], i["hidden"])
    for e in s["lore"]:
        w.x("INSERT INTO lore VALUES(?,?,?,?,?,?,?,?,?,?,?)", e["entry_id"], e["category"], e["title"], J(e["keywords"]), e["objective_truth"], e["hollin_common_knowledge"],
            J(e["specialist_roles"]), e["specialist_knowledge"], e["distance_from_woodshop_miles"], e["discovered_by_player"], e["place_id"])
    for a, b, t, d, note in s["relations"]:
        w.x("INSERT INTO relations VALUES(?,?,?,?,?)", a, b, t, d, note)
    for a, t in s["player_trust"].items():
        w.x("INSERT INTO relations VALUES(?, 'player', ?, 0, 'nine years a neighbour; you know them by sight and by their work')", a, t)
    for p in s["prices"]:
        w.x("INSERT INTO prices VALUES(?,?,?,?,?,?,?,?,?,?)", p["id"], p["name"], p["kind"], p["copper"], p["place"], p["seller"], p["stock"], J(p["tags"]), p["known"], p["material"])
    for r in s["recipes"]:
        w.x("INSERT INTO recipes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", r["id"], r["name"], r["hours"], r["dc"], r["dc_unknown"], J(r["materials"]), J(r["tools"]), r["output"], r["known"], J(r["teachers"]), r["sell"], r["note"])
    for h in s["hazards"]:
        w.x("INSERT INTO hazards(id,rule) VALUES(?,?)", h["id"], J(h))
    for e in s["events"]:
        w.x("INSERT INTO events(id,spec) VALUES(?,?)", e["id"], J(e))
    w.upgrade()
    for text, sens, holders in s["facts"]:
        social.add_fact(w, text, sens, holders)
    w.makers()
    carry.arrange(w)
    shop.upgrade(w)
    parts.upgrade(w)
    sim.plan_day(w, 0)
    sim.week(w)
    sim.move_people(w, None)
    w.commit()
    w.con.execute("VACUUM")
    w.con.close()
