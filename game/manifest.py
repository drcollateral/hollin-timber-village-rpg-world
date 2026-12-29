"""Deterministic descriptions of the scene. These strings are the only source of physical fact any model gets."""
import json

from . import carry, crowd, gear, harm, jobs, land, life, looks, rules, sim, wares, water, wild
from .db import asleep


def qty(it):
    n = it["qty"]
    return (it["name"] if n == 1 else f"{it['name']} (x{n:g})") + (" (lit)" if '"burning"' in (it.get("tags") or "") else "") + (f" ({water.says(it)})" if it.get("litres") else "")


def items_at(world, place):
    """What lies there, and what is in any container there that the player has seen into."""
    return world.all("SELECT * FROM items WHERE holder_type='place' AND holder_id=? AND hidden=0 AND qty>0 AND (inside=0 OR inside IN (SELECT value FROM json_each(?))) ORDER BY id", place, json.dumps(world.get("opened", [])))


def lying(world, place, inside=True):
    """The same in words: what is in a container is named with it."""
    rows = items_at(world, place)
    held = lambda b: [i for i in rows if i["inside"] == b["id"]] if inside else []
    return [(i, qty(i) + (f" (in it: {', '.join(qty(x) for x in held(i))})" if held(i) else "")) for i in rows if not i["inside"]]


def carried(world, slot=None):
    q = "SELECT * FROM items WHERE holder_type='player' AND qty>0"
    rows, shut = world.all(q + (" AND slot=?" if slot else "") + " ORDER BY id", *([slot] if slot else [])), carry.shut(world)
    return [i for i in rows if i["inside"] not in shut]  # not what is in a thing the player has never opened


def npc_items(world, nid, visible_only=True):
    rows = world.all("SELECT * FROM items WHERE holder_type='npc' AND holder_id=? AND qty>0 ORDER BY id", nid)
    return [r for r in rows if not visible_only or (r["slot"] != "pack" and not r["hidden"])]


def body_words(me):
    out = []
    for key, marks in (("hunger", ((88, "weak with hunger"), (60, "hungry"), (40, "could eat"))), ("thirst", water.WORDS), ("fatigue", ((93, "exhausted"), (72, "tired"), (50, "a little tired"))),
                       ("cold", ((85, "dangerously cold"), (45, "chilled through"), (20, "cold")))):
        for lim, word in marks:
            if me.get(key, 0) >= lim:
                out.append(word)
                break
    return out


def exits(world, place=None):
    """Every way out the player can see, with the name they would use for it."""
    place = place or world.here
    out = []
    for l in world.all("SELECT * FROM links WHERE (a=? OR b=?) ORDER BY id", place, place):
        if not l["known"] and l["hidden_dc"]:
            continue
        fwd = l["a"] == place
        other = world.place(l["b"] if fwd else l["a"])
        name = other["name"] if other["known"] else (l["label_ab"] if fwd else l["label_ba"])
        out.append(dict(id=f"e{l['id']}", to=other["id"], name=name, known=other["known"], minutes=l["minutes"], kind=l["kind"]))
    return out


def scene(world, viewer="player"):
    """viewer: 'player' for narrator and referee, or a villager id. Only what that viewer could perceive."""
    me, p, now, w = world.me, world.place(world.here), world.minute, world.get("weather")
    L = [f"Time: {rules.stamp(world, now)}{' (rest day)' if rules.is_rest(now) else ''}. Light: {rules.light(world, now)}.",
         f"Place: {p['name']} ({'indoors' if p['indoor'] else 'outdoors'}). {p['description']}",
         f"Weather: {rules.weather_words(world, now, w)}."]
    if not p["indoor"]:
        L.append(f"Standing water on the ground here: {land.water_words(world, p)}.")
    if water.scene(world, p):
        L.append(water.scene(world, p))
    alive = life.about(world, viewer != "player")
    if alive:
        L.append(f"Living things about (true, and there to be noticed; one of them now and then is enough, and none at all is often right): {'; '.join(alive)}.")
    hz = sim.hazard_here(world, p["id"])
    if hz and not hz[3]:
        L.append(f"On the ground: {hz[1]['sight'][str(hz[2])]}")
    hands = [f"{qty(i)} in {i['slot']}" for i in carried(world) if "hand" in i["slot"]]
    worn = [qty(i) for i in carried(world, "worn")] + [f"{qty(i)} at the belt" for i in carried(world, "belt")] + [f"{qty(i)} on the back" for i in carried(world, "back")]
    seen_by = world.npc(viewer) if viewer != "player" else None
    called = me["name"] if not seen_by or seen_by["knows_player"] else "The stranger"
    L.append(f"{called} (the player, {me['pronouns']}): hands: {', '.join(hands) or 'empty'}; wearing {', '.join(worn) or 'nothing of note'}.")
    if viewer == "player":
        L.append(f"  put away: {'; '.join(carry.stowed(world)) or 'nothing'}; purse {rules.money(me['coin'])}; body: {', '.join(body_words(me) + carry.words(world) + harm.words(world)) or 'well enough'}.")
        k = wild.quarry(world)
        if k:
            L.append(f"In sight: {'a flock or herd of about ' + str(k['flock'] + 1) + ' ' + life.plural(k['name']) + '; the one gone for,' if k.get('flock') else 'a ' + k['name'] + ','} about {k['paces']} paces off{', hurt' if k['depth'] else ''}{', ' + how if (how := wild.seen(world, k)) else ''}.")
        s = wild.sign(world)
        if s and s["told"]:
            L.append(f"Sign found here: {' '.join(s['told'])}")
    elif harm.words(world):
        L.append(f"  {called} is hurt: {', '.join(harm.words(world))}.")
    v = world.npc(viewer) if viewer != "player" else None
    if v:
        L += looks.seen(world, v)
        from . import promises
        L += promises.lines(world, v)
        if water.mood(world, v):
            L.append(water.mood(world, v))
    for n in world.present(awake=False):
        who = "You" if n["id"] == viewer else (sim.label(n) if v is None else n["name"]) + f" ({n['pronouns']})"
        its = [f"{qty(i)}{' (in ' + i['slot'] + ')' if 'hand' in i['slot'] else ''}" for i in npc_items(world, n["id"])]
        hurt = harm.words(world, n["id"])
        L.append(f"{who}: {n['doing']}. Has: {', '.join(its) or 'nothing in hand'}.{' Hurt: ' + ', '.join(hurt) + '.' if hurt else ''}")
    many = crowd.words(world)
    if many:
        L.append(f"Others about, each at their own business: {'; '.join(f'{n}, {does}' for n, does in many)}.")
    here = lying(world, p["id"], v is None)
    if here:
        L.append("Things here: " + "; ".join(said + (f" [{world.npc(i['owner'])['name']}'s]" if i["owner"] and world.npc(i["owner"]) and (v or world.npc(i["owner"])["known_name"]) else "") for i, said in here) + ".")
    from . import agreements
    L += agreements.lines(world, v)
    return "\n".join(L)


def referee_view(world):
    """Everything the player can name, with ids. Nothing the player has not seen."""
    me, here = world.me, world.here
    J = json.loads
    L = ["[SCENE MANIFEST]", scene(world), "", "[PEOPLE HERE]"]
    for n in world.all("SELECT rowid AS rid,* FROM npcs WHERE place=? ORDER BY id", here):
        L.append(f"n{n['rid']} = {sim.label(n)}{' (asleep)' if asleep(n) else ''}{'' if (n['age'] or 0) >= 18 else ' (under 18)'}")
    if crowd.refs(world):
        L += ["[OTHERS ABOUT, any of whom can be spoken to or dealt with by id. Any one of the sort will do if the player does not say which]"] + crowd.refs(world)
    L.append("\n[THINGS WITHIN REACH]")
    half = world.get("altering", {})
    begun = lambda i: f" (half altered into: {half[str(i['id'])]['to']}; alter goes on with it)" if str(i["id"]) in half else ""
    for i in carried(world):
        L.append(f"i{i['id']} = {qty(i)}, player's {i['slot'] if not i['inside'] else 'bag, inside i' + str(i['inside'])} {J(i['tags'])}{begun(i)}")
    for i in items_at(world, here):
        L.append(f"i{i['id']} = {qty(i)}, here{', inside i' + str(i['inside']) if i['inside'] else ''} ({i['kind']}) {J(i['tags'])}{begun(i)}")
    away = [i for p in world.all("SELECT DISTINCT p.id,p.name FROM items i JOIN places p ON p.id=i.holder_id WHERE i.holder_type='place' AND i.owner='player' AND i.qty>0 AND p.known=1 AND p.id<>?", here)
            for i in ({**dict(x), "where": p["name"]} for x in items_at(world, p["id"])) if i["owner"] == "player" and i["kind"] != "fixture"]
    if away:  # only the player ever puts these anywhere
        L.append("\n[THE PLAYER'S OWN THINGS LEFT IN OTHER PLACES]")
        L += [f"i{i['id']} = {qty(i)}, at {i['where']}" for i in away] + [""]
    if wild.quarry(world):
        L.append(f"q = the {wild.quarry(world)['name']} in sight")
    elif (world.get("trail") or {}).get("place") == here:
        L.append(f"There is a blood trail here from a wounded {world.get('trail')['name']}; hunt follows it.")
    elif wild.sign(world):
        L.append("There is animal sign here already found; hunt goes on with it.")
    if me.get("ways"):
        L.append(f"[WAYS OF THEIR OWN] {'; '.join(me['ways'])}")
    L.append(f"\n[WHERE THE PLAYER IS]\n{here} = {world.place(here)['name']}")
    L.append(f"\n[WATER HERE] {water.view(world)}")
    L.append("\n[WAYS OUT]")
    L += [f"{e['id']} = {e['name']} ({e['kind']}, about {e['minutes']} min)" for e in exits(world)]
    L.append("\n[OTHER PLACES THE PLAYER KNOWS]")
    L.append("; ".join(f"{p['id']} = {p['name']}" for p in world.all("SELECT id,name FROM places WHERE known=1 AND id<>?", here)))
    L.append("\n[FOR SALE HERE]")
    for p in (r for r in wares.at(world, here) if r["stock"] > 0):
        L.append(f"p:{p['id']} = {p['name']}, {rules.money(p['copper'])}")
    for n in world.present():
        if gear.grinder(n) and not asleep(n):
            L.append(f"n{world.val('SELECT rowid FROM npcs WHERE id=?', n['id'])} puts an edge on whatever they are handed, all of it for {rules.money(gear.grinding(n))}: sharpen with to that id")
    for o in world.all("SELECT o.* FROM offers o JOIN npcs n ON n.id=o.npc_id WHERE o.open=1 AND n.place=?", here):
        terms = f"offered at {rules.money(o['copper'])}" if o["copper"] else "collect with buy, nothing to pay"
        L.append(f"o{o['id']} = {o['label']}, {terms}")
    for o in world.get("orders", []):
        if "pickup" in o:
            L.append(f"Pending pickup from {sim.label(world.npc(o['npc']))}: {o['thing']}, "
                     f"agreed for {rules.stamp(world, o['ready'])}. Wait for an open offer before collecting.")
    L.append("\n[WORK]" + ("\nshop = a stretch of ordinary shop work for Odrun Pask, only in the woodshop" if world.get("shop_hand", True) else ""))
    L += jobs.view(world)
    L += [f"j{j['id']} = unfinished {j['name']}, {j['done']:g} of {j['hours']:g} hours, at {world.place(j['place'])['name']}" for j in world.all("SELECT * FROM projects WHERE status='open'")]
    L += [f"r:{r['id']} = make {r['name']} ({r['hours']:g} h, needs {r['materials']}, tools {r['tools']})" for r in world.all("SELECT * FROM recipes WHERE known=1")]
    for r in world.all("SELECT * FROM recipes WHERE known=0"):  # only what the player has begun on or been promised; never that a method exists
        if json.loads(r["materials"]) and r["id"] in world.get("learning", {}) or r["id"] in world.get("lessons", {}):
            L.append(f"r:{r['id']} = make {r['name']}, which the player does not properly know how to do yet ({r['hours']:g} h, needs {r['materials']}, tools {r['tools']})")
    tags = sorted({t for i in carried(world) + items_at(world, here) for t in J(i["tags"])})
    L.append(f"tool and material tags within reach: {tags}")
    L.append(f"\n[SKILLS] {me['skills']}")
    recent = world.all("SELECT speaker,kind,text FROM lines WHERE visible=1 AND id>? ORDER BY id DESC LIMIT 14", world.get("life_from", 0))[::-1]
    L.append("\n[JUST BEFORE]")
    L += [f"{r['speaker'] or r['kind']}: {r['text']}" for r in recent]
    return "\n".join(L)
