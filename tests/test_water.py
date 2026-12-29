"""Thirst, water by the litre, rain, and a town that has to carry what it drinks. Everybody and everywhere here is made up."""
import json
import re

import pytest

from conftest import act
from game import actions, crowd, manifest, prompts, rules, schemas, sim, view, water
from game.db import World


def do(w, verb, target="", **kw):
    c = actions.Ctx(w)
    actions.perform(w, act(verb, target, **kw), c)
    return c, " ".join(c.facts)


def thirst(w, n=None):
    if n is not None:
        w.set("player", {**w.me, "thirst": n})
    return w.me["thirst"]


def thing(w, name, litres=0, at="player", **kw):
    i = actions.make_item(w, name, "tool", [], "player" if at == "player" else "place", at, "right hand" if at == "player" else "", "player")
    w.x("UPDATE items SET litres=?,salt=?,foul=? WHERE id=?", litres, kw.get("salt", 0), kw.get("foul", 0), i)
    return i


row = lambda w, i: w.one("SELECT * FROM items WHERE id=?", i)
sky = lambda w, **kw: w.set("weather", {**dict(cloud=1, blow=0, wind=0, rain=0, offset=8, dry_hours=60), **kw})


@pytest.fixture
def salt(world):
    """A town on salt ground, a house in it, and a woman who sells water she has to walk for."""
    base = world.one("SELECT * FROM places WHERE id='yard'")
    for pid, x, kind, indoor, said in (("sa", 7000.0, "town", 0, "A made-up town on salt ground, with salt in the lanes. Everything comes across the salt."), ("sb", 7000.3, "town", 0, "Rows of made-up houses on the salt."),
                                       ("si", 7000.0, "town", 1, "A plain room."), ("far", 7015.0, "country", 0, "Bare stony ground.")):
        p = {**base, "id": pid, "name": f"Test {pid}", "kind": kind, "x": x, "y": 7000.0, "visited": 1, "known": 1, "indoor": indoor, "tags": '["open"]', "description": said, "details": "[]"}
        world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    for a, b in (("sa", "sb"), ("sa", "si")):
        world.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES(?,?,1,'lane',1,0,'a lane','a lane')", a, b)
    n = {**world.npc("odrun"), "id": "k9_1", "name": "Ysolt Brannock", "home": "sb", "place": "sa", "doing": "selling", "is_local": 0, "roles": "[]", "variants": "[]", "held_until": 0, "trade": "water seller", "known_name": 1,
         "persona": "You have a llama and carry water. The spring is forty minutes from town.", "private": "[]", "sched": "6 sb up; 8 sa selling; 18 sb at home; 22 sb asleep", "rest_sched": "6 sb up; 8 sa selling; 18 sb at home; 22 sb asleep"}
    world.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
    world.x("INSERT INTO prices(id,name,kind,copper,place,seller,stock,tags,known,material) VALUES('k9g0','jar of spring water','drink',8,'sa','k9_1',30,'[\"drink\"]',0,'')")
    world.set("place", "sa"); world.set("minute", 3 * 1440 + 600); sky(world)
    crowd.arrive(world); water.settle(world); water.stock(world)
    return world


# ------------------------------------------------------------ thirst
def test_nobody_thinks_of_water_where_it_is_free(world):
    sim.advance(world, 1440 * 2)
    assert thirst(world) < 25 and not any("thirst" in x or "drink" in x for x in manifest.body_words(world.me))
    assert water.known(world, world.npc("odrun")) == [] and water.mood(world, world.npc("odrun")) == ""


def test_thirst_comes_on_sooner_than_hunger_and_sooner_still_with_work_and_heat(salt):
    p, w = salt.place("sa"), salt.get("weather")
    idle, work, hot, asleep = (water.dries(salt, 60, a, p, t, w) for a, t in (("idle", 15), ("work", 15), ("work", 32), ("sleep", 15)))
    assert asleep < 60 * .045 < idle < work < hot


def test_it_slows_and_blunts_before_it_kills(salt):
    thirst(salt, 20); salt.set("place", "far")
    seen, hours = sim.Seen(), 0
    while not seen.cut and hours < 200:
        sim.advance(salt, 60, seen=seen); hours += 1
        if hours == 12:
            assert not water.blunts(salt.me)
    assert 30 < hours < 90 and "thirst" in seen.dead


def test_what_is_eaten_and_drunk_counts(salt):
    out = {}
    for name, kind in (("bean soup", "food"), ("salted fish", "food"), ("small beer", "drink"), ("oatcake", "food")):
        thirst(salt, 50)
        do(salt, "eat", f"i{actions.make_item(salt, name, kind, ['food'] if kind == 'food' else ['drink'], 'player', 'player', 'right hand')}")
        out[name] = thirst(salt)
    assert out["bean soup"] < 45 and out["small beer"] < 45 and out["salted fish"] > 60 and 49 < out["oatcake"] < 53


# ------------------------------------------------------------ vessels
def test_vessels_hold_so_much_and_weigh_by_it(salt):
    from game import carry
    size = {n: water.holds(dict(name=n, kind=k)) for n, k in (("small waterskin", "tool"), ("waterskin", "tool"), ("water jar", "tool"), ("deer skin", "material"), ("jar of honey", "food"), ("jar of nails", "tool"), ("belt knife", "tool"))}
    assert 0 < size["small waterskin"] < size["waterskin"] < size["water jar"] and not any(size[n] for n in ("deer skin", "jar of honey", "jar of nails", "belt knife"))
    i = thing(salt, "bucket")
    empty = carry.load(salt)
    salt.x("UPDATE items SET litres=9 WHERE id=?", i)
    assert carry.load(salt) > empty + 9 and "full of fresh water" in manifest.scene(salt) and "full of fresh water" in json.dumps(view.state(salt), default=str)


def test_drinking_pouring_and_sharing(salt):
    a, b = thing(salt, "waterskin", 3), thing(salt, "cup")
    thirst(salt, 70)
    _, said = do(salt, "drink", f"i{a}")
    assert thirst(salt) < 32 and row(salt, a)["litres"] == pytest.approx(1.5)
    do(salt, "pour", f"i{a}", to=f"i{b}")
    assert row(salt, b)["litres"] == pytest.approx(.3) and row(salt, a)["litres"] == pytest.approx(1.2)
    salt.x("UPDATE npcs SET place='sa',doing='selling' WHERE id='k9_1'")
    c, _ = do(salt, "pour", f"i{a}", to="Ysolt")
    assert c.addressed == ["k9_1"] and row(salt, a)["litres"] == pytest.approx(.7)
    do(salt, "pour", f"i{a}")
    assert row(salt, a)["litres"] == 0


def test_they_drink_what_they_have_without_being_told_to(salt):
    i = thing(salt, "waterskin", 1)
    thirst(salt, 45)
    seen = sim.Seen(); sim.advance(salt, 10, seen=seen)
    assert thirst(salt) < 20 and row(salt, i)["litres"] == 0


def test_salt_and_foul_water(salt):
    i = thing(salt, "waterskin", 3, salt=35)
    thirst(salt, 50); do(salt, "drink", f"i{i}")
    assert thirst(salt) > 60
    before = row(salt, i)["litres"]; sim.advance(salt, 10)
    assert row(salt, i)["litres"] == before  # nobody drinks that unless they say so
    j, ill = thing(salt, "waterskin", 3, foul=1), 0
    for t in range(40):
        salt.set("minute", salt.minute + 500); salt.x("UPDATE items SET litres=3,foul=1 WHERE id=?", j); thirst(salt, 60)
        do(salt, "drink", f"i{j}"); ill += bool(actions.harm.load(salt, "player")["poison"])
    assert ill


def test_boiling_cures_what_is_foul_and_not_what_is_salt(salt):
    i = thing(salt, "clay pot", 3, foul=.8, salt=2)
    salt.x("DELETE FROM items WHERE holder_type='player' AND name='tinderbox'")
    assert "no fire" in do(salt, "cook", f"i{i}")[1]
    salt.x("UPDATE places SET tags='[\"home\"]' WHERE id='si'"); salt.set("place", "si")
    do(salt, "cook", f"i{i}")
    assert row(salt, i)["foul"] < .01 and row(salt, i)["salt"] >= 2


def test_nothing_goes_in_a_vessel_with_water_and_an_open_one_goes_in_no_bag(salt):
    from game import carry
    b, bag, k = thing(salt, "bucket", 5), thing(salt, "canvas bag"), thing(salt, "whistle")
    salt.x("UPDATE items SET kind='container' WHERE id=?", bag)
    cup, skin = thing(salt, "cup", .3), thing(salt, "waterskin", 1)
    assert not carry.fits(salt, row(salt, k), row(salt, b)) and not carry.fits(salt, row(salt, cup), row(salt, bag)) and carry.fits(salt, row(salt, skin), row(salt, bag))


# ------------------------------------------------------------ the town
def test_a_dry_town_is_supplied_by_a_sum_that_comes_out(salt):
    k, s = water.scarce(salt, salt.place("si"))
    x = s["sells"][0]
    assert k == "sa" and s["walk"] == 40 and s["noun"] == "spring" and x["jar"] * x["jars"] <= x["trips"] * x["load"] + x["jar"] and x["trip"] == 100
    p = salt.place(s["source"])
    assert not p["known"] and salt.val("SELECT minutes FROM links WHERE a='sa' AND b=?", p["id"]) == 40  # a stranger is not told of it
    was = salt.val("SELECT COUNT(*) FROM places"), salt.get("supply")
    water.settle(salt)
    assert was == (salt.val("SELECT COUNT(*) FROM places"), salt.get("supply"))
    # enough runs for everybody, but they wait in the morning
    assert water._flow(s) * 17 > s["heads"] * water.A_DAY and water.queue(salt, s, 8)[1] > water.queue(salt, s, 14)[1] and water.queue(salt, s, 20)[1] < 30


def test_the_seller_walks_for_it_and_sells_out_of_what_she_brought(salt):
    s, where, left = salt.get("supply")["sa"], set(), []
    salt.set("minute", 4 * 1440)
    for _ in range(144):
        sim.jump(salt, 10)
        where.add(salt.npc("k9_1")["place"]); left.append(salt.val("SELECT stock FROM prices WHERE id='k9g0'"))
    assert {s["source"], water.AWAY, "sa", "sb"} <= where and 0 < max(left) <= s["sells"][0]["jars"] and left[-1] <= 2
    assert salt.npc("k9_1")["persona"].startswith("You have a llama") and salt.val("SELECT copper FROM prices WHERE id='k9g0'") == 8


def test_her_trade_falls_after_rain(salt):
    n, x = salt.npc("k9_1"), salt.get("supply")["sa"]["sells"][0]
    dry = len(water._times(n, x, "sa", False))
    salt.set("minute", 5 * 1440 + 1000); water.stock(salt); a = salt.val("SELECT stock FROM prices WHERE id='k9g0'")
    salt.set("rained", 20); water.stock(salt); b = salt.val("SELECT stock FROM prices WHERE id='k9g0'")
    assert len(water._times(n, x, "sa", True)) == dry - 1 and b > a


def buyable(w):
    w.set("minute", 5 * 1440 + 600); w.x("UPDATE npcs SET place='sa',doing='selling',held_until=? WHERE id='k9_1'", 10 ** 9); w.x("UPDATE prices SET stock=20 WHERE id='k9g0'")
    w.set("player", {**w.me, "coin": 500})


def test_water_is_bought_into_what_the_player_has_or_in_a_lent_jar(salt):
    buyable(salt)
    jar = salt.get("supply")["sa"]["sells"][0]["jar"]
    own = thing(salt, "waterskin")
    do(salt, "buy", "p:k9g0")
    lent = salt.one("SELECT * FROM items WHERE owner='k9_1' AND notes LIKE 'lent%'")
    assert row(salt, own)["litres"] + (lent["litres"] if lent else 0) == pytest.approx(jar, abs=.31)
    n = lambda: salt.val("SELECT COUNT(*) FROM items WHERE owner='k9_1' AND notes LIKE 'lent%'")
    for _ in range(6):
        c, said = do(salt, "buy", "p:k9g0")
    assert n() == 2 and "no more than two" in said and salt.me["coin"] > 500 - 8 * 6
    one = salt.one("SELECT * FROM items WHERE owner='k9_1' AND notes LIKE 'lent%'")
    salt.x("UPDATE items SET litres=0 WHERE id=?", one["id"])
    do(salt, "buy", "p:k9g0")
    assert n() == 2 and row(salt, one["id"])["litres"] > 0  # the same jar, filled again
    do(salt, "give", f"i{one['id']}", to="Ysolt")
    assert row(salt, one["id"])["holder_type"] == "npc"


def test_filling_at_the_spring_means_waiting_a_turn(salt):
    i = thing(salt, "bucket")
    c, said = do(salt, "fill", f"i{i}")
    assert "no water here" in said and row(salt, i)["litres"] == 0
    s = salt.get("supply")["sa"]
    salt.set("place", s["source"]); salt.set("minute", 5 * 1440 + 8 * 60)
    assert "Waiting here" in manifest.scene(salt) and any("with jars" in n for n, _ in crowd.words(salt)) and "for the taking" in manifest.referee_view(salt)
    c, said = do(salt, "fill", f"i{i}")
    assert row(salt, i)["litres"] == pytest.approx(9) and c.minutes > 5 and "wait your turn" in said
    thirst(salt, 60); do(salt, "drink")
    assert thirst(salt) < 20


def test_those_waiting_can_be_spoken_to_and_belong_to_the_town(salt):
    s = salt.get("supply")["sa"]
    salt.set("place", s["source"]); salt.set("minute", 5 * 1440 + 8 * 60)
    n = actions.person(salt, "water fetcher")
    assert n and n["home"] == "sa" and n["place"] == s["source"] and "WATER WHERE YOU LIVE" in prompts.persona_block(salt, n)


def test_people_of_a_dry_town_know_how_it_is_and_the_price_decides_what_they_say_of_it(salt):
    n = {**salt.npc("k9_1"), "id": "x", "name": "Tam Orrel"}
    said = " ".join(water.known(salt, n))
    assert "Ysolt Brannock sells it" in said and "day's pay" in said and "40 minutes" in said
    salt.x("UPDATE prices SET copper=1 WHERE id='k9g0'")
    said = " ".join(water.known(salt, n))
    assert "not dear" in said and "day's pay" not in said
    assert "You bring it yourself" in " ".join(water.known(salt, salt.npc("k9_1")))


def test_somebody_may_spare_a_drink(salt):
    salt.x("UPDATE npcs SET place='si',held_until=? WHERE id='k9_1'", 10 ** 9); salt.set("place", "si")
    n, r = salt.npc("k9_1"), schemas.Reaction.model_construct(deed="give_item", deed_ref="water", deed_to="player", deed_copper=0, someone=None, job=None)
    thirst(salt, 20)
    assert "water" not in dict(actions.goods_of(salt, n))
    thirst(salt, 70)
    line, note = actions.deed(salt, n, r)
    assert "drink of water" in line and thirst(salt) < 45
    thirst(salt, 70)
    assert "water" not in dict(actions.goods_of(salt, n))  # once a day is kindness


# ------------------------------------------------------------ rain
def test_rain_is_caught_by_the_size_of_what_is_out_in_it(salt):
    cup, tub, indoors, stopped = thing(salt, "cup", at="sa"), thing(salt, "tub", at="sa"), thing(salt, "tub", at="si"), thing(salt, "bottle", at="sa")
    salt.set("place", "far")  # and whether or not anybody is there
    for _ in range(3):
        water.rain(salt, 2.5)
    assert 0 < row(salt, cup)["litres"] < .1 < row(salt, tub)["litres"] == pytest.approx(2.25) and not row(salt, indoors)["litres"] and row(salt, stopped)["litres"] < .02


def test_a_roof_or_a_cloth_gathers_far_more_and_the_first_of_it_is_bad(salt):
    tub, cloth = thing(salt, "tub"), thing(salt, "wool blanket")
    do(salt, "catch_rain", f"i{tub}", weapon=f"i{cloth}")
    assert row(salt, cloth)["holder_id"] == "sa"
    water.rain(salt, .7); first = row(salt, tub)
    assert first["litres"] > 1 and first["salt"] > 3 and first["foul"] > .3
    for _ in range(6):
        water.rain(salt, 2.5)
    assert row(salt, tub)["salt"] < first["salt"] / 3
    big = thing(salt, "barrel")
    do(salt, "catch_rain", f"i{big}", detail="roof")
    water.rain(salt, 7)
    assert row(salt, big)["litres"] > 50
    actions.move_item(salt, row(salt, cloth), "player", "player", "right hand")
    n = row(salt, tub)["litres"]; water.rain(salt, 1)
    assert row(salt, tub)["litres"] - n == pytest.approx(.3, abs=.02) or row(salt, tub)["litres"] == 40  # only what falls straight in


def test_no_rain_is_caught_as_snow_or_under_a_roof(salt):
    tub = thing(salt, "tub", at="sa")
    water.hour(salt, {**salt.get("weather"), "rain": 3}, -3)
    assert row(salt, tub)["litres"] == 0
    salt.set("place", "si"); i = thing(salt, "bowl")
    assert "roof over it" in do(salt, "catch_rain", f"i{i}")[1]


def test_the_town_catches_its_own(salt):
    sky(salt, rain=2, cloud=3)
    assert "put out whatever they own" in manifest.scene(salt)
    for _ in range(4):
        water.hour(salt, salt.get("weather"), 12)
    assert water.plenty(salt) and "rained lately" in water.mood(salt, salt.npc("k9_1"))


# ------------------------------------------------------------ everything else
def test_words_that_only_look_like_a_well(salt):
    for said, dry in (("A made-up town on salt ground, salt and well trodden, as well as it can be.", True), ("Salt on the ground, and no stream near it.", True), ("Salt on the ground. The village well stands open.", False), ("Salt works beside a stream.", False)):
        salt.x("UPDATE places SET description=? WHERE id='sa'", said)
        assert water.judge(salt, "sa")["carried"] is dry, said


def test_an_old_world_has_drunk_as_usual(world, tmp_path):
    me = world.me; me.pop("thirst"); world.set("player", me)
    for c in ("litres", "salt", "foul", "holds"):
        world.x(f"ALTER TABLE items DROP COLUMN {c}")
    n = world.val("SELECT COUNT(*) FROM items")
    path = world.con.execute("PRAGMA database_list").fetchone()[2]
    w = World(path)
    assert w.me["thirst"] == 15 and w.val("SELECT COUNT(*) FROM items WHERE litres=0") == n and not water.old(w)
    w.con.close()


def test_the_words_the_models_get(salt):
    assert {"drink", "fill", "pour", "catch_rain"} <= set(schemas.Verb.__args__) and all(re.search(rf"\b{v}\b", prompts.REFEREE) for v in ("drink", "fill", "pour", "catch_rain"))
    assert "[WATER HERE] none" in manifest.referee_view(salt)
