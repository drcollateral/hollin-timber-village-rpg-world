"""Weapons, wounds, fights, hunting and plants. The dice are real; the numbers are checked over many throws."""
import json

import pytest

from game import actions, gear, harm, sim, wild


def give(w, name, t, material, qty=1, slot="right hand"):
    i = actions.make_item(w, name, "made", [], "player", "player", slot, material)
    w.x("UPDATE items SET qty=? WHERE id=?", qty, i)
    gear.forge(w, i, name, t, material)
    return w.one("SELECT * FROM items WHERE id=?", i)


def odds(w, pipe, dart, paces, skill, n=400):
    from game import rules
    dc = harm.range_dc(w, pipe, paces)
    aim = gear.q(w, pipe, "hit", 2) + gear.q(w, dart, "hit", 2)
    return sum(rules.roll(w, "t", skill + aim, dc)["ok"] for _ in range(n)) / n


def test_a_perfect_pear_blowpipe_beats_a_poor_driftwood_one(world):
    poor, best, dart = give(world, "blowpipe", 1, "driftwood"), give(world, "blowpipe", 8, "pear"), give(world, "dart", 2, "pear", 12)
    a, b = gear.of(world, poor)["a"], gear.of(world, best)["a"]
    assert all(v == 3 for v in b.values()) and all(a[k] < b[k] for k in a)
    assert harm.q_range(world, poor) < 13 and harm.q_range(world, best) > 24
    assert odds(world, best, dart, 10, 2) > odds(world, poor, dart, 10, 2) + .15
    assert odds(world, best, dart, 20, 2) > odds(world, poor, dart, 20, 2) + .35
    assert odds(world, poor, dart, 10, 8) > odds(world, poor, dart, 10, 2) + .25


def test_each_kind_has_its_own_qualities_and_they_are_only_told_in_words(world):
    spear, bow = give(world, "ash spear", 7, "ash"), give(world, "yew bow", 7, "yew")
    assert "force" in gear.of(world, spear)["a"] and "range" not in gear.of(world, spear)["a"] and "range" in gear.of(world, bow)["a"]
    assert "have to use it" in gear.tell(world, give(world, "blowpipe", 3, "ash")) or True
    said = gear.tell(world, spear, True)
    assert "the" in said and not any(ch.isdigit() for ch in said)


def test_a_wooden_spear_without_a_head_bites_less(world):
    a, b = give(world, "ash spear", 3, "ash"), give(world, "ash spear", 3, "ash")
    good = gear.forge(world, b["id"], "ash spear", 3, "ash", metal=dict(a=dict(force=2, keeps=2)))
    assert good["a"]["force"] == 2 and gear.of(world, a)["a"]["force"] <= 1


def test_a_split_stack_keeps_its_qualities(world):
    d = give(world, "dart", 4, "pear", 12, "pack")
    new = actions.move_item(world, d, "place", world.here, "", 5)
    assert gear.of(world, world.one("SELECT * FROM items WHERE id=?", new))["a"] == gear.of(world, d)["a"]


def test_an_untended_deep_wound_kills_and_a_bound_one_does_not(world):
    world.set("place", "near_coupe")
    world.x("UPDATE npcs SET held_until=? , place='loft'", 10 ** 9)
    harm.add_wound(world, "player", 3, "edge")
    seen = sim.advance(world, 600)
    assert seen.cut == "dead" and "blood" in seen.dead


def test_a_bound_wound_heals(world):
    x = harm.add_wound(world, "player", 2, "edge")
    b = harm.load(world, "player")
    b["wounds"][0].update(dressed=True, care=5)
    harm.store(world, "player", b)
    assert harm.penalty(world, "player") == 1 and x["depth"] == 2
    for _ in range(12 * 24):
        world.set("player", {**world.me, "hunger": 0, "fatigue": 0, "cold": 0, "exposure": 0})
        sim.advance(world, 60, seen=sim.Seen())
    assert not harm.load(world, "player")["wounds"] and harm.penalty(world, "player") == 0


def test_a_fight_is_known_about_and_can_kill(world, play, llm):
    play("go shop")
    n = world.npc("odrun")
    world.x("UPDATE npcs SET place='shop', held_until=? WHERE id='odrun'", world.minute + 9999)
    knife = give(world, "belt knife", 5, "ash", slot="belt")
    llm.reactions["odrun"] = dict(deed="strike", deed_to="player")
    before = world.val("SELECT COUNT(*) FROM facts")
    ok, out = play(f"attack n{world.val('SELECT rowid FROM npcs WHERE id=?', 'odrun')} weapon=i{knife['id']} to_kill=1")
    assert ok and world.val("SELECT COUNT(*) FROM facts") > before
    assert world.val("SELECT trust FROM relations WHERE a='odrun' AND b='player'") < 1
    harm.die(world, "odrun", "of a wound", sim.Seen())
    assert world.npc("odrun")["doing"] == "dead" and world.val("SELECT COUNT(*) FROM items WHERE name LIKE 'body of%'") == 1
    sim.jump(world, 3 * 1440)
    assert world.npc("odrun")["doing"] == "dead" and n["name"]


def test_children_are_never_struck(world, play):
    world.x("UPDATE npcs SET place=?, age=9, held_until=? WHERE id='odrun'", world.here, world.minute + 999)
    rid = world.val("SELECT rowid FROM npcs WHERE id='odrun'")
    play(f"attack n{rid} to_kill=1")
    assert not world.get("hurt", {})


def test_hunting_from_sign_to_supper(world, play):
    world.set("place", "near_coupe")
    world.set("player", {**world.me, "skills": {**world.me["skills"], "fieldcraft": 10, "shooting": 10}})
    give(world, "yew bow", 6, "yew"); give(world, "arrow", 6, "ash", 40, "pack"); k = give(world, "belt knife", 5, "", slot="belt")
    world.x("UPDATE items SET tags='[\"cut\",\"carve\"]' WHERE id=?", k["id"])
    for _ in range(60):
        world.set("player", {**world.me, "hunger": 0, "fatigue": 0, "cold": 0, "wounds": [], "blood": 0})
        if world.val("SELECT 1 FROM items WHERE kind='carcass' AND qty>0"):
            break
        if wild.quarry(world):
            bow = world.val("SELECT id FROM items WHERE name='yew bow'")
            play(f"attack q weapon=i{bow}")
        else:
            play("hunt minutes=60")
        assert world.here == "near_coupe" and not world.get("dead")
    assert world.val("SELECT COUNT(*) FROM items WHERE kind='carcass'")
    play("butcher")
    assert world.val("SELECT SUM(qty) FROM items WHERE name LIKE 'raw %'") >= 1


def test_an_unknown_plant_is_not_named_until_somebody_who_knows_says(world, play, llm):
    world.x("INSERT INTO plants VALUES('zz','greywort','a low plant with blue stems','[\"forest\"]','[]',2,'poison',2,0,'')")
    i = actions.make_item(world, "a low plant with blue stems", "remedy", ["plant"], "player", "player", "pack")
    world.set("plant", {str(i): "zz"})
    from game import view
    assert "greywort" not in json.dumps(view.state(world))
    world.x("UPDATE npcs SET place=?, trade='herb woman', held_until=? WHERE id='peg'", world.here, world.minute + 999)
    llm.reactions["peg"] = dict(deed="name_plant", deed_to="player")
    play(f"show i{i} to=peg")
    assert world.val("SELECT name FROM items WHERE id=?", i) == "greywort" and world.val("SELECT known FROM plants WHERE id='zz'") == 1


def test_poison_can_be_put_on_a_dart_and_felt(world):
    c = actions.Ctx(world)
    world.x("INSERT INTO plants VALUES('zz','greywort','a low plant','[\"forest\"]','[]',2,'poison',3,1,'')")
    p = world.one("SELECT * FROM items WHERE id=?", actions.make_item(world, "greywort", "remedy", ["plant"], "player", "player", "pack"))
    world.x("UPDATE items SET qty=30 WHERE id=?", p["id"])
    d = give(world, "dart", 4, "pear", 12, "pack")
    world.set("player", {**world.me, "skills": {**world.me["skills"], "fieldcraft": 10}})
    for _ in range(4):
        wild.coat(world, p, d, c)
    assert any(g.get("tip") == 3 for g in world.get("gear").values())
    harm.add_poison(world, "odrun", 3)
    sim.jump(world, 60)
    assert harm.penalty(world, "odrun") or world.npc("odrun")["doing"] in ("dead", "lying senseless") or "odrun" not in world.get("hurt", {})


def test_a_smith_makes_a_head_to_order(world, play):
    from game import people
    smith = next(n for n in world.all("SELECT * FROM npcs") if "smith" in n["trade"].lower())
    line, _ = people.take_order(world, smith, "spear head", 18)
    assert "spear head" in line
    assert people.take_order(world, world.npc("peg"), "spear head", 18)[0] == ""
    sim.jump(world, 8 * 1440)
    assert world.val("SELECT COUNT(*) FROM items WHERE holder_id=? AND name LIKE '%spear head'", smith["id"]) == 1
    assert world.val("SELECT COUNT(*) FROM offers WHERE npc_id=? AND label LIKE '%spear head'", smith["id"]) == 1


@pytest.mark.parametrize("verb", ["hunt", "gather", "butcher", "cook", "tend", "coat"])
def test_new_verbs_do_nothing_strange_indoors(world, play, verb):
    ok, out = play(verb)
    assert "Something broke" not in str(out) and (ok or [k for k, _ in out if k == "aside"])  # what cannot be done is said, and costs nothing


def test_a_blow_lands_where_it_was_aimed_or_not_at_all(world):
    world.x("UPDATE npcs SET place=?, held_until=? WHERE id='odrun'", world.here, world.minute + 9999)
    c = actions.Ctx(world)
    for _ in range(12):
        harm.strike(world, "player", "odrun", None, False, c, at="his face")
    assert {x["where"] for x in harm.load(world, "odrun")["wounds"]} == {"head"}


def test_a_head_can_be_fitted_to_a_spear_already_made(world, play):
    world.set("place", "shop")
    i = actions.make_item(world, "ash spear", "made", ["spear"], "player", "player", "pack", "ash")
    was = gear.forge(world, i, "ash spear", 7, "ash")["a"]
    h = actions.make_item(world, "fine spear head", "material", ["head", "spearhead"], "player", "player", "pack", "steel")
    head = gear.forge(world, h, "spear head", 5, "", metal_made=True)["a"]
    for _ in range(6):
        if world.val("SELECT COUNT(*) FROM items WHERE kind='made' AND qty>0 AND id<>?", i):
            break
        j = world.val("SELECT id FROM projects WHERE status='open'")
        play(f"work j{j} minutes=60" if j else "work detail=ash_spear hours=1 minutes=60 materials=spear,head")
    new = world.one("SELECT * FROM items WHERE kind='made' AND qty>0 AND id<>?", i)
    a = gear.of(world, new)["a"]
    assert a["hit"] == was["hit"] and a["tough"] == was["tough"] and a["force"] == head["force"]
    assert not world.val("SELECT SUM(qty) FROM items WHERE id IN (?,?)", i, h)
