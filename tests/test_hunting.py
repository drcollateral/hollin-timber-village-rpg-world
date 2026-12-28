"""Animals follow the land, looking always tells something true, and what is told adds up."""
import json

import pytest

from game import craft, land, life, manifest, view, wild


@pytest.fixture
def flat(world, monkeypatch):
    """Open low ground with one water bird that lives on it, by day."""
    p = {**world.one("SELECT * FROM places WHERE id='yard'"), "id": "zz", "name": "the test flat", "kind": "country", "x": 400.0, "y": 400.0, "visited": 1, "known": 1, "indoor": 0, "tags": '["open","low"]'}
    world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    world.x("DELETE FROM beasts")
    world.x("INSERT INTO beasts(id,name,size,tags,wary,fierce,meat,hide,hours,known,area) VALUES('b1','flamingo',2,'[\"low\"]',10,0,2,'','[0,24]',1,'zz')")
    monkeypatch.setattr(life, "_list", lambda: {})  # this one kind and no other, and no other water but what falls
    monkeypatch.setattr(life, "_waters", lambda w, rid: None)
    monkeypatch.setattr(life, "together", lambda *a: 1)
    world.set("place", "zz")
    world.set("minute", 5 * 1440 + 600)
    world.set("weather", dict(cloud=1, blow=2, wind=1, rain=0, offset=0, dry_hours=60))
    return world


def water(w, wet):
    """So much water on the ground, and long enough for the animals to have come or gone."""
    w.set("wet", wet)
    w.set("regions", {}); w.set("feeds", {})
    w.x("DELETE FROM living")
    life.arrive(w)


def days_about(w):
    b, start = w.one("SELECT * FROM beasts"), w.minute
    n = 0
    for d in range(200):
        w.set("minute", start + d * 1440)
        n += life.abroad(w, w.place("zz"), b)
    w.set("minute", start)
    return n / 200


def day_when(w, about):
    b = w.one("SELECT * FROM beasts")
    while life.abroad(w, w.place("zz"), b) != about:
        w.set("minute", w.minute + 1440)



def seek(w, a=None, good=0):
    """One look at an animal so easy or so hard to read that the dice do not matter much. The facts it gives."""
    from conftest import act
    from game.actions import Ctx
    me = w.me
    me["fatigue"] = 0
    w.set("player", me)
    w.x("UPDATE beasts SET wary=?", 11 - good)
    c = Ctx(w)
    wild.hunt(w, a or act("hunt", detail="flamingo", minutes=30), c)
    return " ".join(c.facts)


def test_rain_fills_the_low_ground_and_dry_days_empty_it():
    rain, dry = dict(rain=2, wind=1), dict(rain=0, wind=2)
    wet = 0
    for _ in range(24):
        wet = land.soak(wet, rain, 12)
    assert wet > 30
    hours = 0
    while wet and hours < 1000:
        wet, hours = land.soak(wet, dry, 16), hours + 1
    assert 24 < hours < 24 * 6 and land.soak(20, dry, -5) == 20


def test_bone_dry_they_are_very_sparse_and_after_rain_common(flat):
    """The player's own rule for them."""
    water(flat, 0)
    b, p = flat.one("SELECT * FROM beasts"), flat.place("zz")
    assert life.numbers(flat, p, b) == 0 and days_about(flat) < .2
    water(flat, 30)
    assert life.numbers(flat, p, b) == 3 and days_about(flat) == 1


def test_the_water_is_a_fact_for_whoever_writes(flat):
    water(flat, 0)
    assert "Standing water on the ground here: none; the ground is dry." in manifest.scene(flat)
    water(flat, 30)
    assert "wide and shallow" in manifest.scene(flat) and "wide and shallow" in manifest.scene(flat, "odrun")
    flat.set("place", "shop")
    assert "Standing water" not in manifest.scene(flat)


def test_an_older_save_starts_dry_and_fills_with_the_weather(flat):
    assert flat.get("wet") is None and land.standing(flat, flat.place("zz")) == 0
    from game import sim
    sim.jump(flat, 60 * 24 * 30)
    assert flat.get("wet") is not None


def test_a_poor_look_still_tells_something_and_looks_add_up(flat):
    water(flat, 30)
    first = seek(flat, good=-30)
    assert "Tracks of a flamingo" in first and not wild.quarry(flat)
    assert "Sign found here: Tracks of a flamingo" in manifest.scene(flat) and "Sign found" not in manifest.scene(flat, "odrun")
    second = seek(flat, good=-30)  # as bad as can be, twice: it is found all the same, a good way off
    assert wild.quarry(flat) and wild.quarry(flat)["paces"] == 70 and "come on a flamingo" in second


def test_a_good_look_tells_more_and_all_of_it_is_the_same_story(flat):
    water(flat, 30)
    flat.x("UPDATE beasts SET hours='[0,24]'")
    whole = None
    for good in (3, -30):
        flat.set("sign", None); flat.set("quarry", None)
        seek(flat, good=good)
        told = (flat.get("sign") or dict(told=[]))["told"]
        whole = whole or told
        assert told == whole[:len(told)]


def test_a_look_when_there_are_none_says_so_and_why(flat):
    water(flat, 0)
    day_when(flat, False)
    poor, good = seek(flat, good=-30), seek(flat, good=30)
    assert "old tracks of a flamingo" in poor and "nothing fresh" in poor and "standing water" not in poor
    assert "It comes for standing water, and there is none on this ground now." in good
    assert not wild.quarry(flat) and not wild.sign(flat)


def test_out_of_its_hours_it_is_told_when_it_comes_out(flat):
    water(flat, 30)
    flat.x("UPDATE beasts SET hours='[18,22]'")
    assert "not abroad at this hour; it comes out towards evening" in seek(flat, good=30)


def test_an_animal_nobody_has_named_is_not_named_by_its_tracks(flat):
    water(flat, 30)
    flat.x("UPDATE beasts SET known=0")
    from conftest import act
    t = seek(flat, act("hunt", minutes=30), good=-30)
    assert "flamingo" not in t and "about the size of a fox" in t
    assert "flamingo" not in json.dumps(view.state(flat))


def test_who_caught_them_for_a_living_knows_their_habits(flat):
    b = flat.one("SELECT * FROM beasts")
    for trade, n in (("flamingo catcher", 3), ("hunter", 1), ("cobbler", 0), ("", 0)):
        flat.set("trade", trade)
        assert wild.habits(flat, b) == n
    water(flat, 0)
    day_when(flat, False)
    flat.set("trade", "flamingo catcher")
    assert "It comes for standing water" in seek(flat, good=-30)


def test_a_way_of_their_own_becomes_a_skill(flat):
    from conftest import act
    water(flat, 30)
    for d in range(6):
        for _ in range(4):
            flat.set("sign", None); flat.set("quarry", None)
            seek(flat, act("hunt", detail="flamingo", minutes=20, way="walking backwards", way_helps=9))
        flat.set("minute", flat.minute + 1440)
        water(flat, 30)
    x = flat.me["ways"]["walking backwards"]
    assert x["level"] >= 2 and any(s["name"] == "walking backwards" and s["level"] == x["level"] for s in view.state(flat)["skills"])
    assert "[WAYS OF THEIR OWN] walking backwards" in manifest.referee_view(flat)
    assert "ways" not in {k for k in flat.me["skills"]} and craft.skills(flat)


def test_one_that_ran_is_easier_to_come_up_with_again(flat):
    water(flat, 30)
    seek(flat, good=-30); seek(flat, good=-30)
    from game.actions import Ctx
    wild.startle(flat, wild.quarry(flat), Ctx(flat), 2, "")
    assert not wild.quarry(flat) and wild.sign(flat)["score"] == 1


def test_cold_tracks_are_no_help(flat):
    water(flat, 30)
    seek(flat, good=-30)
    flat.set("minute", flat.minute + wild.COLD + 1)
    assert not wild.sign(flat)
