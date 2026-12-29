"""The web of trust, debts and talk, as a directed graph."""
import networkx as nx

from . import rules, vectors
from .db import asleep


def graph(world, local=False):
    g = nx.DiGraph()
    only = " WHERE %s NOT GLOB 'k[0-9]*' OR %s IN (SELECT id FROM npcs WHERE is_local=1)" if local else ""
    for n in world.all("SELECT id, talk, is_local FROM npcs" + (" WHERE is_local=1" if local else "")):
        g.add_node(n["id"], **n)
    for r in world.all("SELECT * FROM relations" + (only % ("a", "a") if local else "")):
        g.add_edge(r["a"], r["b"], trust=r["trust"], debt=r["debt"], note=r["note"])
    return g


def trust(g, a, b):
    if g.has_edge(a, b):
        return g[a][b]["trust"]
    # friends of friends: people who share a trusted neighbour start a little warmer
    if a in g and b in g:
        via = [min(g[a][m]["trust"], g[m][b]["trust"]) for m in set(g.successors(a)) & set(g.predecessors(b))]
        return max([0] + [v / 3 for v in via])
    return 0


def feeling(world, a, b):
    """What one feels about another: what is written, or what years in one place would have made of it."""
    from . import regard
    t = world.val("SELECT trust FROM relations WHERE a=? AND b=?", a, b)
    return regard.at_first(world, a, b) if t is None else t


def shift(world, a, b, d):
    if world.val("SELECT 1 FROM relations WHERE a=? AND b=?", a, b):
        world.x("UPDATE relations SET trust=MAX(-5,MIN(5,trust+?)) WHERE a=? AND b=?", d, a, b)
    else:
        world.x("INSERT INTO relations VALUES(?,?,?,0,'')", a, b, max(-5, min(5, feeling(world, a, b) + d)))


def add_fact(world, text, sens, holders, about=()):
    fid = world.x("INSERT INTO facts(text,sens,about,minute) VALUES(?,?,?,?)", text, sens, ",".join(about), world.minute).lastrowid
    for h in holders:
        world.x("INSERT OR IGNORE INTO fact_holders VALUES(?,?,NULL,?)", fid, h, world.minute)
    return fid


def gossip_hour(world):
    """People awake in the same place may pass on what they know. Touchier things need more trust."""
    g = graph(world, True)
    rooms = {}
    for n in world.all("SELECT * FROM npcs WHERE is_local=1"):
        if not asleep(n) and n["place"]:
            rooms.setdefault(n["place"], []).append(n)
    for place, folk in sorted(rooms.items()):
        if len(folk) < 2 or place == world.here:
            continue  # when the player is in the room, the villagers speak for themselves
        for a in folk:
            held = world.all("SELECT f.* FROM facts f JOIN fact_holders h ON h.fact_id=f.id WHERE h.npc_id=? ORDER BY f.id DESC LIMIT 25", a["id"])
            for b in folk:
                if a is b:
                    continue
                t = trust(g, a["id"], b["id"])
                r = rules.rng(world, "gossip", world.minute // 60, a["id"], b["id"])
                if r.random() > .10 + .025 * a["talk"]:
                    continue
                for f in held:
                    if f["sens"] * 1.5 > t or t < -1 or b["id"] in (f["about"] or "").split(","):
                        continue
                    if world.val("SELECT 1 FROM fact_holders WHERE fact_id=? AND npc_id=?", f["id"], b["id"]):
                        continue
                    world.x("INSERT INTO fact_holders VALUES(?,?,?,?)", f["id"], b["id"], a["id"], world.minute)
                    vectors.remember(world, b["id"], f"{a['name']} told you: {f['text']}", "told")
                    break


def tense_pairs(world, groups, n):
    """Pick the pairs with the most between them, for private scenes the player never sees."""
    g, scored = graph(world, True), []
    done = set(map(tuple, world.get("recent_pairs", [])))
    for place, minute, folk in groups:
        for i, a in enumerate(folk):
            for b in folk[i + 1:]:
                pair = tuple(sorted((a, b)))
                e1 = g.get_edge_data(a, b) or {}
                e2 = g.get_edge_data(b, a) or {}
                if not e1 and not e2:
                    continue
                s = abs(e1.get("trust", 0)) + abs(e2.get("trust", 0)) + (2 if e1.get("debt") or e2.get("debt") else 0) \
                    + 2 * abs(e1.get("trust", 0) - e2.get("trust", 0)) - (6 if pair in done else 0)
                s += rules.rng(world, "pair", minute, *pair).random() * 4
                scored.append((s, pair, place, minute))
    out, used = [], set()
    for s, pair, place, minute in sorted(scored, reverse=True):
        if not used & set(pair):
            used |= set(pair)
            out.append((pair, place, minute))
        if len(out) >= n:
            break
    world.set("recent_pairs", (world.get("recent_pairs", []) + [list(p) for p, _, _ in out])[-6:])
    return out
