"""An edge on a tool, wherever there is a stone, or from somebody whose work it is."""
import pytest

from conftest import act
from game import actions, gear, manifest, prompts
from test_going import at_shop


@pytest.fixture
def away(world):
    """A knife gone dull, a purse, and a yard with no stone in it. Whoever is there is a grinder by trade."""
    at_shop(world)
    world.set("place", "yard"); world.set("edge", 20)
    for i in manifest.carried(world):
        world.x("UPDATE items SET qty=0 WHERE id=?", i["id"])
    k = actions.make_item(world, "small knife", "tool", ["cut", "carve"], "player", "player", "right hand", "steel")
    gear.forge(world, k, "small knife", 3, "", metal_made=True)
    g = world.get("gear"); g[str(k)]["keen"] = 10; world.set("gear", g)
    me = world.me; me["coin"] = 20; world.set("player", me)
    world.x("UPDATE npcs SET place='shop' WHERE place='yard'")
    world.x("UPDATE npcs SET place='yard',trade='knife grinder',age=40,doing='at work' WHERE id='odrun'")
    return k


def sharpen(world, **k):
    c = actions.Ctx(world)
    actions.perform(world, act("sharpen", **k), c)
    return " ".join(c.facts)


def keen(world, k):
    return world.get("gear")[str(k)]["keen"]


def test_no_stone_and_nobody_paid_is_no_edge(world, away):
    assert "no stone here" in sharpen(world) and "for pay" in sharpen(world) and keen(world, away) == 10


@pytest.mark.parametrize("stone", ["whetstone", "small grindstone", "oilstone"])
def test_a_stone_will_do_anywhere(world, away, stone):
    actions.make_item(world, stone, "tool", [], "player", "player", "pack", "stone")
    assert "keen edge" in sharpen(world) and keen(world, away) == 100


def test_any_other_stone_will_not(world, away):
    actions.make_item(world, "honey stone jar", "made", [], "player", "player", "pack", "stone")
    assert "no stone here" in sharpen(world)


def test_paid_for_at_their_price(world, away):
    who, purse = world.npc("odrun"), world.npc("odrun")["coin"]
    price = gear.grinding(who)
    assert "for " in sharpen(world, to="Odrun") and keen(world, away) == 100
    assert world.me["coin"] == 20 - price and world.npc("odrun")["coin"] == purse + price
    sharpen(world, to="Odrun")
    assert world.me["coin"] == 20 - price  # nothing dull, so nothing to pay for


@pytest.mark.parametrize("change", ["offer", "poor", "trade", "bare"])
def test_what_is_refused_costs_nothing(world, away, change):
    coin = 20
    if change == "poor":
        me = world.me; me["coin"] = coin = 1; world.set("player", me)
    if change == "trade":
        world.x("UPDATE npcs SET trade='baker' WHERE id='odrun'")
    if change == "bare":
        world.x("UPDATE items SET qty=0 WHERE id=?", away)
    sharpen(world, to="Odrun", copper=1 if change == "offer" else 0)
    assert world.me["coin"] == coin and keen(world, away) == 10


def test_both_sides_know_the_price(world, away):
    from game import rules
    price = rules.money(gear.grinding(world.npc("odrun")))
    assert f"all of it for {price}" in manifest.referee_view(world)
    said = lambda n: str(prompts.npc_messages(world, world.npc(n), "Answer."))
    assert f"tools for {price}" in said("odrun") and "[YOUR WORK]" not in said("berta")


@pytest.mark.parametrize("trade,does", [("blacksmith", 1), ("knife grinder", 1), ("tinker", 1), ("smith's apprentice", 0), ("goldsmith", 0), ("baker", 0)])
def test_whose_work_it_is(trade, does):
    assert gear.grinder(dict(trade=trade, age=30, doing="")) == bool(does)
