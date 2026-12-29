"""The world tick. Everything that happens because time passed happens here, seen or not."""
import json
import re

from . import carry, craft, crowd, fires, harm, land, life, looks, owners, people, regard, rules, social, vectors, wares, water
from .db import asleep, in_hollin

STEP = 10  # minutes


class Seen:
    """What reached the player while time passed."""

    def __init__(self):
        self.lines, self.cut, self.minutes, self.dead = [], None, 0, None

    def add(self, text):
        if text and text not in self.lines:
            self.lines.append(text)


# ---------------------------------------------------------------- schedules
def _parse(sched):
    out = []
    for part in sched.split(";"):
        m = re.match(r"\s*(\d+)(?::(\d+))? (\w+) (.*?)\s*(?:\{(.+)\})?\s*$", part)
        out.append((int(m[1]) * 60 + int(m[2] or 0), m[3], m[4], m[5]))
    return out


def scheduled(npc, minute):
    """Where this person means to be: (place, doing, tool)."""
    d = rules.day(minute)

    def table(day):
        for v in json.loads(npc["variants"]):
            c = v["cond"]
            if day % c["mod"] in c["days"]:
                return _parse(v["sched"])
        return _parse(npc["rest_sched"] if day % 7 == 6 else npc["sched"])

    t, now = rules.tod(minute), None
    for start, place, doing, tool in table(d):
        if start <= t:
            now = (place, doing, tool)
    return now or table(d - 1)[-1][1:]


def settle_tools(world, npc, tool):
    for it in world.all("SELECT * FROM items WHERE owner=? AND rest_type IS NOT NULL AND ((holder_type='npc' AND holder_id=?) OR holder_type='place')", npc["id"], npc["id"]):
        if tool and it["name"] == tool:
            world.x("UPDATE items SET holder_type='npc', holder_id=?, slot='right hand' WHERE id=?", npc["id"], it["id"])
            tool = None
        elif it["holder_type"] == "npc" and it["slot"] != it["rest_slot"]:
            world.x("UPDATE items SET holder_type=rest_type, holder_id=rest_id, slot=rest_slot WHERE id=?", it["id"])


def move_people(world, seen):
    now, here = world.minute, world.here
    awake_player = not world.get("asleep", False)
    level, hurt = _worst_level(world), world.get("hurt", {})
    carry_it = set(water.carriers(world))
    town, here_ = json.dumps(sorted(world.near(1))), f" {here} "  # everybody of the town the player is in goes about their own day, wherever in it they live and work
    for n in world.all("""SELECT * FROM npcs WHERE is_local=1 OR id NOT GLOB 'k[0-9]*' OR variants<>'[]' OR home IN (SELECT value FROM json_each(?)) OR place=?
                          OR instr(sched,?)>0 OR instr(rest_sched,?)>0 ORDER BY id""", town, here, here_, here_):
        if n["held_until"] > now:
            continue
        place, doing, tool = n["id"] in carry_it and water.errand(world, n, now) or scheduled(n, now)
        if n["is_local"] and level["level"] >= 1 and place != n["home"]:
            p = world.place(place)
            if set(p["tags"]) & level["tags"] and not p["indoor"] and rules.light(world, now) != "daylight":
                place, doing, tool = n["home"], "indoors with the door shut", None
        if n["is_local"] and n["id"] in hurt and harm.penalty(world, n["id"]) >= 2:
            place, doing, tool = n["home"], "lying up, hurt", None
        if place == n["place"] and doing == n["doing"]:
            continue
        if place != n["place"] and awake_player and here in (place, n["place"]) and seen is not None:
            who = label(n)
            seen.add(f"{who} leaves." if here == n["place"] else f"{who} comes in." if world.place(here)["indoor"] else f"{who} comes along.")
        world.x("UPDATE npcs SET place=?, doing=? WHERE id=?", place, doing, n["id"])
        settle_tools(world, n, tool)


WOKEN = ("just woken, and not pleased", "just woken", "awake, and talking")


def wake(world, n):
    """Somebody asleep is woken. In the night they are not glad of it. False if they are past waking."""
    if n["doing"].startswith(("lying senseless", "dead")):
        return False
    night = not 300 <= rules.tod(world.minute) < 1260
    world.x("UPDATE npcs SET doing=?, held_until=MAX(held_until,?) WHERE id=?", WOKEN[0 if night else 1], world.minute + 30, n["id"])
    world.set("woken", {**world.get("woken", {}), n["id"]: world.turn})
    return True


def keep_company(world, spoken_to):
    """Whoever is spoken to stays, and stays awake: half an hour after the last words if they would be asleep by now, or until the player has gone."""
    now, woken = world.minute, world.get("woken", {})
    for nid in dict.fromkeys(spoken_to):
        n = world.npc(nid)
        if asleep(n):
            if not wake(world, n):
                continue
            woken = world.get("woken", {})
        elif nid in woken and woken[nid] < world.turn and n["doing"] in WOKEN:
            world.x("UPDATE npcs SET doing=? WHERE id=?", WOKEN[2], nid)
        due = asleep(dict(doing=scheduled(n, now)[1]))
        world.x("UPDATE npcs SET held_until=MAX(held_until,?) WHERE id=?", now + (30 if due else 15), nid)
    left = {}
    for nid, turn in woken.items():
        n = world.npc(nid)
        if n and n["doing"] in WOKEN:
            if n["place"] == world.here:
                left[nid] = turn
            else:
                world.x("UPDATE npcs SET held_until=? WHERE id=?", now, nid)
    if left != world.get("woken", {}):
        world.set("woken", left)


def label(npc):
    """The name the player has for someone. Strangers stay strangers until named."""
    return npc["name"] if npc["known_name"] else npc["epithet"][:1].upper() + npc["epithet"][1:]


# ---------------------------------------------------------------- hazards
def _rule(h):
    return json.loads(h["rule"])


def _hours_ok(hours, t):
    a, b = hours[0] * 60, hours[1] * 60
    return a <= t < b if a < b else t >= a or t < b


def tick_hazards(world, minutes):
    now, w = world.minute, world.get("weather")
    m, _ = rules.date(world, now)
    temp = rules.temperature(world, now, w)
    for h in world.all("SELECT * FROM hazards"):
        r, c = _rule(h), _rule(h)["when"]
        ok = temp <= c.get("temp_max", 99) and w["wind"] <= c.get("wind_max", 9) and not (c.get("no_rain") and w["rain"]) \
            and _hours_ok(c["hours"], rules.tod(now)) and (m + 1) in c["months"]
        onset = h["onset"] + minutes if ok else 0
        level, streak, last = h["level"], h["streak"], h["last_day"]
        if ok and onset >= r["onset_min"]:
            night = rules.day(now + 720)  # one night counts once, whichever side of midnight
            if last != night:
                streak = streak + 1 if last == night - 1 else 1
                last = night
            cap = min(r["max_level"], 1.5 + r["day_bonus_dry"] * streak)
            level = min(cap, level + r["rise_per_hour"] * minutes / 60)
        elif not ok:
            level = max(0, level - r["fall_per_hour"] * (1 + w["wind"] / 3) * minutes / 60)
        world.x("UPDATE hazards SET level=?,onset=?,streak=?,last_day=? WHERE id=?", level, onset, streak, last, h["id"])


def _worst_level(world):
    best = dict(level=0, tags=set())
    for h in world.all("SELECT * FROM hazards"):
        lv = int(h["level"])
        r = _rule(h)
        if r.get("npc_shelter") and lv > best["level"]:
            best = dict(level=lv, tags=set(r["tags_by_level"][str(lv)]))
    return best


def hazard_here(world, place):
    """(rule, level) of whatever is lying in this place, else None."""
    p = world.place(place)
    for h in world.all("SELECT * FROM hazards"):
        r, lv = _rule(h), int(h["level"])
        if lv >= 1 and set(p["tags"]) & set(r["tags_by_level"][str(lv)]):
            if p["indoor"] and set(p["tags"]) & set(r["exempt_indoor_tags"]):
                continue
            return h["id"], r, lv, p["indoor"]
    return None


def flame_test(world, place):
    """What a naked flame held near the ground does here."""
    hz = hazard_here(world, place)
    return hz[1]["flame"] if hz and hz[2] >= 1 and not hz[3] else None


def expose(world, minutes, seen, resting):
    me, hz = world.me, hazard_here(world, world.here)
    ex, stage0 = me.get("exposure", 0), me.get("stage", -1)
    raised = "loft" in world.here
    if hz and not raised:
        _, r, lv, indoor = hz
        rate = r["exposure_per_min"][str(lv)] * (r["indoor_factor"] if indoor else 1) * (r["lying_factor"] if resting else 1)
        ex += rate * minutes
    else:
        rate = 3.0
        ex = max(0, ex - rate * minutes)
        r = hz[1] if hz else _rule(world.one("SELECT * FROM hazards LIMIT 1"))
    stage = -1
    for i, s in enumerate(r["stages"]):
        if ex >= s["at"]:
            stage = i
    me["exposure"], me["stage"] = round(ex, 2), stage
    me["fog_mod"] = r["stages"][stage].get("mod", 0) if stage >= 0 else 0
    world.set("player", me)
    if stage > stage0:
        s = r["stages"][stage]
        if s.get("death") or s.get("collapse"):
            collapse(world, seen)
        elif not world.get("asleep", False):
            seen.add(s["text"])
            seen.cut = seen.cut or "body"
        # someone asleep is not woken by it


def collapse(world, seen, cause=None):
    """Somebody may come by. In the woods, nobody does. cause: words like 'of cold'; None for somebody who simply does not wake."""
    now, me, p = world.minute, world.me, world.place(world.here)
    foe = (world.get("foe") or {}).get("npc") if (world.get("foe") or {}).get("kill") else None
    saviours = [n for n in world.all("SELECT * FROM npcs WHERE place=? ORDER BY is_local DESC, id", world.here) if not asleep(n) and n["id"] != foe]
    h = rules.tod(now) / 60
    if not saviours and in_hollin(p) and 5 <= h <= 22.5 and rules.rng(world, "found", now).random() < .7:
        saviours = [n for n in world.all("SELECT * FROM npcs WHERE is_local=1 AND age BETWEEN 15 AND 62") if not asleep(n)][:1]
    if saviours:
        who = saviours[0]
        me.update(exposure=0, stage=-1, fog_mod=-1, fatigue=60, cold=0, thirst=30, poison=[], blood=min(me.get("blood", 0), 50), fever=min(me.get("fever", 0), 60))
        for x in me.get("wounds", []):
            x.update(dressed=True, care=max(x["care"], 3))
        world.set("player", me)
        up_the_lane = who["is_local"] and in_hollin(p) and world.npc("peg")["doing"] != "dead"
        if up_the_lane:
            world.set("place", "pegs")
        world.set("asleep", False)
        jump(world, 360)
        if up_the_lane:
            seen.add(f"You do not remember the next part. You wake on a pallet in {label(world.npc('peg'))+"'s" if world.npc('peg')['known_name'] else 'somebody\'s'} cottage with {'your wounds bound' if me.get('wounds') else 'a splitting head'} and hours gone. {label(who)} carried you up the lane.")
            vectors.remember(world, who["id"], f"You found {me['name']} lying senseless and carried them up to Peg's.", "event")
            social.add_fact(world, f"{me['name']} was found lying senseless and carried up to Peg's.", 0, [who["id"], "peg"])
        else:
            seen.add(f"You do not remember the next part. You come round where you fell, with a blanket under you and hours gone. {label(who)} is beside you{', and your wounds are bound' if me.get('wounds') else ''}.")
            vectors.remember(world, who["id"], f"You found {me['name'] if who['knows_player'] else 'a stranger'} lying senseless and looked after them until they came round.", "event")
        seen.cut = "rescued"
    else:
        seen.dead = f"{me['name']} died {cause}, with nobody by." if cause else "You were found asleep, and could not be woken."
        seen.cut = "dead"
        world.set("dead", seen.dead)


# ---------------------------------------------------------------- events
def plan_day(world, d):
    m, _ = rules.date(world, d * 1440)
    pool = []
    for e in world.all("SELECT * FROM events WHERE json_extract(spec,'$.area') IS NULL"):
        s = json.loads(e["spec"])
        if s["day"] is not None:
            if s["day"] == d:
                world.x("INSERT INTO planned(event_id,minute) VALUES(?,?)", e["id"], d * 1440 + s["at"])
            continue
        if (s["months"] and (m + 1) not in s["months"]) or d - e["last_day"] < s["gap"]:
            continue
        pool.append((e["id"], s))
    r = rules.rng(world, "plan", d)
    for _ in range(r.choice([2, 3, 3, 4])):
        if not pool:
            break
        eid, s = r.choices(pool, [s["weight"] for _, s in pool])[0]
        pool = [p for p in pool if p[0] != eid]
        at = r.randrange(s["hours"][0] * 60, s["hours"][1] * 60)
        world.x("INSERT INTO planned(event_id,minute) VALUES(?,?)", eid, d * 1440 + at)
        world.x("UPDATE events SET last_day=? WHERE id=?", d, eid)
    _plan_area(world, d)


def _plan_area(world, d):
    """Happenings in the country the player is in, drawn apart so that they never crowd out Hollin's own."""
    near = world.near(5)
    pool = [(e["id"], s) for e in world.all("SELECT * FROM events WHERE json_extract(spec,'$.area') IN (SELECT value FROM json_each(?)) ORDER BY id", json.dumps(sorted(near)))
            for s in [json.loads(e["spec"])] if d - e["last_day"] >= s["gap"]]
    r = rules.rng(world, "area", d)
    for eid, s in r.sample(pool, min(len(pool), r.choice([1, 1, 2]))):
        world.x("INSERT INTO planned(event_id,minute) VALUES(?,?)", eid, d * 1440 + r.randrange(s["hours"][0] * 60, s["hours"][1] * 60))
        world.x("UPDATE events SET last_day=? WHERE id=?", d, eid)


def run_events(world, seen):
    now, name = world.minute, world.me["name"]
    for p in world.all("SELECT * FROM planned WHERE done=0 AND minute<=? ORDER BY minute", now):
        spec = world.val("SELECT spec FROM events WHERE id=?", p["event_id"])
        if not spec:
            world.x("UPDATE planned SET done=1 WHERE id=?", p["id"])
            continue
        s = json.loads(spec)
        at_place = [n for n in s["memories"] if world.val("SELECT place FROM npcs WHERE id=?", n) == s["place"]]
        if s["memories"] and not at_place and s["day"] is None:
            # the people it happens to are not there; try again a little later, then let it go
            world.x("UPDATE planned SET tries=tries+1, minute=minute+40, done=(tries>=5) WHERE id=?", p["id"])
            continue
        world.x("UPDATE planned SET done=1 WHERE id=?", p["id"])
        for nid, text in s["memories"].items():
            vectors.remember(world, nid, text, "event")
        if s["fact"]:
            social.add_fact(world, s["fact"]["text"], s["fact"]["sens"], s["fact"]["holders"])
        if world.here == s["place"] and not world.get("asleep", False):
            present = set(s["memories"]) <= set(at_place)
            if present:
                seen.add(s["text"])


# ---------------------------------------------------------------- body and wages
def body(world, minutes, seen, activity):
    me = world.me
    sleeping = activity == "sleep"
    me["hunger"] = min(100, me["hunger"] + minutes * (.03 if sleeping else .055 if activity == "work" else .045))
    if sleeping:
        me["fatigue"] = max(0, me["fatigue"] - minutes * .2)
    else:
        me["fatigue"] = min(100, me["fatigue"] + minutes * (.12 * (carry.TIRING[carry.burden(world)] if activity == "travel" else 1) if activity in ("work", "travel") else .08))
    looks.wear_on(me, minutes, activity)
    p, w = world.place(world.here), world.get("weather")
    t = rules.temperature(world, world.minute, w)
    me["thirst"] = min(water.FULL, me["thirst"] + water.dries(world, minutes, activity, p, t, w))
    if not sleeping:
        water.sip(world, me, p, seen)
    warm = world.val("SELECT COUNT(*) FROM items WHERE holder_type='player' AND slot='worn' AND tags LIKE '%\"warm\"%'")
    chill = 0
    if not p["indoor"]:
        chill = max(0, (6 if warm else 12) - t) * .006 * (1 + w["wind"] * .15 + w["rain"] * .5) * minutes
        me["cold"] = min(100, me.get("cold", 0) + chill)
    if p["indoor"] or not chill:
        me["cold"] = max(0, me.get("cold", 0) - minutes * 1.2)
    world.set("player", me)
    for key, marks in (("hunger", ((60, "Your stomach is complaining."), (88, "You are weak with hunger."))),
                       ("thirst", water.FELT),
                       ("fatigue", ((72, "You are tired."), (93, "You can hardly keep your eyes open."))),
                       ("cold", ((45, "You are chilled through and your fingers are clumsy."), (85, "You have stopped shivering, which is not a good sign.")))):
        for limit, text in marks:
            flag = f"{key}{limit}"
            told = me.setdefault("told", [])
            if me[key] >= limit and flag not in told and not sleeping:
                told.append(flag)
                seen.add(text)
            elif me[key] < limit - 8 and flag in told:
                told.remove(flag)
    world.set("player", me)
    if me["cold"] >= 100 and not seen.dead:
        collapse(world, seen, "of cold")
    if me["thirst"] >= water.FULL and not seen.dead and seen.cut != "rescued":
        collapse(world, seen, "of thirst")


def _shop_wood(world):
    return world.all("SELECT * FROM items WHERE kind='material' AND owner='odrun' AND holder_type='place' AND holder_id='shop'")


def week(world):
    """People earn, shelves fill and the shop's timber is replaced, a part each week, towards how things stood at the start."""
    base = world.get("base")
    if not base:
        return world.set("base", dict(coin={n["id"]: max(240, n["coin"]) for n in world.all("SELECT id,coin FROM npcs")}, stock={p["id"]: p["stock"] for p in world.all("SELECT id,stock FROM prices")},
                                      wood=[{k: i[k] for k in ("name", "tags", "material", "notes", "qty")} for i in _shop_wood(world)]))
    for n, c in base["coin"].items():
        world.x("UPDATE npcs SET coin=MIN(?,coin+?) WHERE id=? AND coin<?", c, c / 3, n, c)
    for p, s in base["stock"].items():
        world.x("UPDATE prices SET stock=MIN(?,stock+?) WHERE id=? AND stock<?", s, max(1, s // 3), p, s)
    craft.makers_week(world)
    have = {i["name"]: i for i in _shop_wood(world)}
    for b in base["wood"]:
        more = max(1, round(b["qty"] / 3))
        if b["name"] in have:
            world.x("UPDATE items SET qty=MIN(?,qty+?) WHERE id=? AND qty<?", b["qty"], more, have[b["name"]]["id"], b["qty"])
        else:
            world.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes,qty) VALUES(?,'material',?,'place','shop','','odrun',?,?,?)", b["name"], b["tags"], b["material"], b["notes"], more)


def pay_wages(world, seen):
    """The shop squares up on the evening before rest day."""
    now, due = world.minute, world.get("wages_due", 0)
    if due >= 1 and rules.day(now) % 7 == 5 and rules.tod(now) >= 1050 and world.here == "shop" and world.val("SELECT place FROM npcs WHERE id='odrun'") == "shop":
        me = world.me
        me["coin"] += round(due)
        world.set("player", me)
        world.set("wages_due", 0)
        seen.add(f"Odrun Pask counts out what the shop owes you for the week: {rules.money(round(due))}.")


# ---------------------------------------------------------------- the clock itself
def _step(world, minutes, seen, activity, resting):
    old = world.minute
    new = old + minutes
    world.set("minute", new)
    if new // 60 != old // 60:
        sky = rules.step_weather(world, world.get("weather"), new)
        world.set("weather", sky)
        world.set("wet", land.soak(world.get("wet", 0), sky, rules.temperature(world, new, sky)))
        social.gossip_hour(world)
        owners.hour(world)
        crowd.arrive(world)
        water.hour(world, sky, rules.temperature(world, new, sky))
        wares.hour(world)
        regard.hour(world, None if world.get("asleep", False) or activity == "sleep" else seen)
    if rules.day(new) != rules.day(old):
        plan_day(world, rules.day(new))
        people.depart(world)
        people.finish_orders(world)
        life.day(world)
        world.set("taken", {k: v - 1 for k, v in world.get("taken", {}).items() if v > 1})
        if rules.day(new) % 7 == 0 or not world.get("base"):
            week(world)
    fires.burn(world, seen, not world.get("asleep", False) and activity != "sleep")
    tick_hazards(world, minutes)
    move_people(world, seen)
    harm.find_bodies(world)
    run_events(world, seen)
    harm.tick(world, minutes, seen, activity != "none")
    if seen.cut in ("dead", "rescued"):
        return
    if activity != "none":
        body(world, minutes, seen, activity)
        pay_wages(world, seen)
        expose(world, minutes, seen, resting)


def jump(world, minutes):
    """Move the world on without touching the player's body."""
    dull = Seen()
    while minutes > 0:
        s = min(STEP, minutes)
        _step(world, s, dull, "none", False)
        minutes -= s


def advance(world, minutes, activity="idle", resting=False, seen=None):
    """Pass time. Stops early if something happens to the player."""
    seen = seen or Seen()
    before = hazard_here(world, world.here)
    seen.minutes = getattr(seen, "minutes", 0)
    while minutes > 0 and not seen.cut:
        s = min(STEP, minutes)
        _step(world, s, seen, activity, resting)
        minutes -= s
        seen.minutes += s
        after = hazard_here(world, world.here)
        if after and not after[3] and activity != "sleep" and (not before or after[2] > before[2]):
            seen.add(after[1]["sight"][str(after[2])])
            if not before:
                seen.cut = seen.cut or "hazard"
        before = after
    return seen


def groups_between(world, start, end):
    """Who would have been alone together, awake, during a stretch of time. Used for off-screen scenes."""
    out = []
    for minute in range(start + 30, end, 60):
        rooms = {}
        for n in world.all("SELECT * FROM npcs WHERE is_local=1"):
            place, doing, _ = scheduled(n, minute)
            if not asleep(dict(doing=doing)) and place != world.here:
                rooms.setdefault(place, []).append(n["id"])
        out += [(p, minute, sorted(f)) for p, f in rooms.items() if len(f) > 1]
    return out
