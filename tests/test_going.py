"""Going over to somebody in the room, and going out and back in one turn."""
from conftest import act
from game import actions, manifest


def at_shop(w):
    w.set("place", "shop")
    w.set("minute", 10 * 60)
    w.x("UPDATE npcs SET place='shop',doing='at the bench' WHERE id='odrun'")
    w.x("UPDATE places SET known=1 WHERE id IN (SELECT b FROM links WHERE a='shop' UNION SELECT a FROM links WHERE b='shop')")
    return next(e for e in manifest.exits(w) if e["minutes"] <= 1)


def test_walking_over_to_somebody_here_is_not_a_journey(world):
    """'I take off the jacket and walk over to OD'"""
    at_shop(world)
    rid = world.val("SELECT rowid FROM npcs WHERE id='odrun'")
    for ref in (f"n{rid}", "Odrun", "odrun"):
        c = actions.Ctx(world)
        actions.perform(world, act("go", ref), c)
        assert world.here == "shop" and c.addressed == ["odrun"] and "no way" not in " ".join(c.facts) and c.minutes == 1


def test_up_to_the_loft_and_back_to_somebody(world, play):
    """'I toss it up the ladder into my loft, and go find OD'"""
    way = at_shop(world)
    i = actions.make_item(world, "loose wool thread", "made", [], "player", "player", "right hand")
    ok, _ = play(f"go {way['id']}; put_down i{i}; go shop; gesture to=Odrun")
    it = world.one("SELECT * FROM items WHERE id=?", i)
    assert ok and world.here == "shop" and (it["holder_type"], it["holder_id"]) == ("place", way["to"])


def test_the_referee_is_told_where_the_player_is(world):
    at_shop(world)
    v = manifest.referee_view(world)
    assert f"[WHERE THE PLAYER IS]\nshop = {world.place('shop')['name']}" in v


def test_a_place_by_its_plain_name(world):
    way = at_shop(world)
    c = actions.Ctx(world)
    actions.perform(world, act("go", world.place(way["to"])["name"]), c)
    assert world.here == way["to"]


def test_nothing_more_is_done_after_a_way_that_is_not_there(world, play):
    at_shop(world)
    i = actions.make_item(world, "cup", "made", [], "player", "player", "right hand")
    play(f"go nowhere_at_all; put_down i{i}")
    assert world.here == "shop" and world.val("SELECT holder_type FROM items WHERE id=?", i) == "player"


def test_a_place_the_player_has_never_heard_of_is_not_given_away(world):
    at_shop(world)
    p = world.one("SELECT * FROM places WHERE known=0 AND id NOT IN (SELECT b FROM links WHERE a='shop' UNION SELECT a FROM links WHERE b='shop')")
    for ref in (p["id"], p["name"]):
        c = actions.Ctx(world)
        actions.perform(world, act("go", ref), c)
        assert world.here == "shop" and c.stuck and c.facts == ["You know of no way there from here."]
