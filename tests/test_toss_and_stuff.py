"""Throwing a thing through to the next room, and what a thing made out of another is made of."""
import json

from conftest import act
from game import actions, alter, manifest


def at_shop(w):
    w.set("place", "shop")
    w.set("minute", 10 * 60)
    return next(e for e in manifest.exits(w) if e["minutes"] <= 1)


def give(w, name, kind="made", slot="right hand", material="", tags=()):
    return actions.make_item(w, name, kind, list(tags), "player", "player", slot, material)


def do(w, verb, target, **k):
    c = actions.Ctx(w)
    actions.perform(w, act(verb, target, **k), c)
    return c


def test_tossed_up_the_ladder(world):
    """'I toss it up the ladder into my loft'"""
    way, i = at_shop(world), give(world, "loose wool thread")
    do(world, "put_down", f"i{i}", to=way["id"])
    it = world.one("SELECT * FROM items WHERE id=?", i)
    assert (it["holder_type"], it["holder_id"]) == ("place", way["to"]) and world.here == "shop"


def test_not_a_long_way_nor_a_great_thing(world):
    way, i, big = at_shop(world), give(world, "loose wool thread"), give(world, "oak table", slot="left hand")
    assert "too big" in do(world, "put_down", f"i{big}", to=way["id"]).facts[0]
    world.x("UPDATE links SET minutes=9")
    assert "too far" in do(world, "put_down", f"i{i}", to=way["id"]).facts[0]
    assert {r["holder_type"] for r in world.all("SELECT holder_type FROM items WHERE id IN (?,?)", i, big)} == {"player"}


def test_both_shirts_come_down_to_wool_thread(world):
    """'Tear down the shirts to reusable thread': two in, two out, and both of them wool."""
    at_shop(world)
    a, b = give(world, "low v-necked shirt"), give(world, "crude makeshift shirt", slot="left hand")
    for i in (a, b):
        c = do(world, "work", f"i{i}", detail="loose wool thread", hours=.5, difficulty="easy", materials=["wool"])
        assert not any("not enough" in f for f in c.facts), c.facts
    out = world.all("SELECT * FROM items WHERE name LIKE '%wool thread%' AND qty>0")
    assert sum(x["qty"] for x in out) == 2 and all(x["material"] == "wool" and json.loads(x["tags"]) == ["wool"] for x in out)
    assert not world.one("SELECT 1 FROM items WHERE id IN (?,?) AND qty>0", a, b)


def test_a_thing_is_never_made_of_its_own_name(world):
    at_shop(world)
    row = lambda i: world.one("SELECT * FROM items WHERE id=?", i)
    assert alter.stuff(row(give(world, "low v-necked shirt"))) == "wool"
    assert alter.stuff(row(give(world, "linen shirt"))) == "linen"
    assert alter.stuff(row(give(world, "old boots"))) == "leather"
    assert alter.stuff(row(give(world, "chair", material="ash"))) == "ash"
