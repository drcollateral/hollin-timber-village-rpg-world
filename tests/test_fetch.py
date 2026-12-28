"""Fetching something from another place, all in one turn."""
import pytest

from conftest import act
from game import actions, manifest
from test_going import at_shop


@pytest.fixture
def left(world):
    """A thing of the player's own, left one room away."""
    way = at_shop(world)
    i = actions.make_item(world, "odd carved board", "made", [], "place", way["to"], "", owner="player")
    world.x("UPDATE items SET owner='player' WHERE id=?", i)
    return i, way


@pytest.mark.parametrize("by", ["id", "board", "carved board"])
def test_there_and_back_with_it(world, play, left, by):
    i, way = left
    ok, _ = play(f"go {way['id']}; take {f'i{i}' if by == 'id' else by.replace(' ', '_')}; go shop")
    it = world.one("SELECT * FROM items WHERE id=?", i)
    assert ok and world.here == "shop" and it["holder_type"] == "player"


def test_it_is_listed_with_where_it_is(world, left):
    i, way = left
    v = manifest.referee_view(world)
    assert f"i{i} = " in v and "LEFT IN OTHER PLACES" in v and world.place(way["to"])["name"] in v
    other = actions.make_item(world, "strange foreign lamp", "made", [], "place", way["to"], "")
    world.x("UPDATE items SET owner='odrun' WHERE id=?", other)
    assert "strange foreign lamp" not in manifest.referee_view(world)  # only their own: the rest is for going to see


def test_without_it_the_rest_is_not_done(world, play, left):
    _, way = left
    ok, _ = play(f"go {way['id']}; take silver_trumpet; go shop; say text=Here_it_is")
    assert ok and world.here == way["to"]


def test_the_other_things_are_still_taken(world, play, left):
    i, way = left
    play(f"go {way['id']}; take silver_trumpet; take i{i}; go shop")
    assert world.here == way["to"] and world.val("SELECT holder_type FROM items WHERE id=?", i) == "player"


def test_what_is_somebody_elses_is_not_taken_by_a_guess(world, left):
    i, way = left
    world.x("UPDATE items SET owner='odrun' WHERE id=?", i)
    world.set("place", way["to"])
    c = actions.Ctx(world)
    actions.perform(world, act("take", "carved board"), c)
    assert c.missing and world.val("SELECT holder_type FROM items WHERE id=?", i) == "place"


@pytest.mark.parametrize("by", ["id", "carved board"])
def test_what_is_in_hand_already_stops_nothing(world, by):
    at_shop(world)
    i = actions.make_item(world, "odd carved board", "made", [], "player", "player", "right hand")
    c = actions.Ctx(world)
    actions.perform(world, act("take", f"i{i}" if by == "id" else by), c)
    assert not c.missing and "already" in c.facts[0]
