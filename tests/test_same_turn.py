"""A step of a turn can use what the steps before it changed: the place walked to, and what came to hand. And a stranger's name is not known until it is said."""
import pytest

from game import actions, names, prompts


@pytest.fixture
def bakery(world):
    """The player in the yard, by day, with the baker at the bakehouse."""
    world.set("place", "yard")
    world.set("minute", 1440 + 600)
    world.x("UPDATE npcs SET place='bakehouse', held_until=? WHERE id='hetty'", world.minute + 900)
    world.set("player", {**world.me, "coin": 500, "hunger": 60})
    return world


def held(w):
    return [r["name"] for r in w.all("SELECT name FROM items WHERE holder_type='player' AND kind='food' AND qty>0")]


def clear_food(w):
    w.x("UPDATE items SET qty=0 WHERE holder_type='player' AND kind='food'")


@pytest.mark.parametrize("what", ["something to eat", "some food", "loaf", "a loaf of bread", "p:loaf"])
def test_walk_in_and_buy_something_to_eat(bakery, what):
    from conftest import act
    clear_food(bakery)
    c = actions.Ctx(bakery)
    actions.perform(bakery, act("go", "bakehouse"), c)
    actions.perform(bakery, act("buy", what), c)
    assert bakery.here == "bakehouse" and held(bakery) == ["loaf of bread"] and "You buy loaf of bread" in " ".join(c.facts)


def test_a_wrong_id_from_before_the_walk_still_buys_food(bakery):
    """As it happened: the plan named a thing of the room, and the outward line said what was wanted."""
    from conftest import act
    clear_food(bakery)
    c = actions.Ctx(bakery)
    actions.perform(bakery, act("go", "bakehouse"), c)
    trough = bakery.val("SELECT id FROM items WHERE holder_id='bakehouse' AND holder_type='place'")
    actions.perform(bakery, act("buy", f"i{trough}", outward="Clev buys something to eat."), c)
    assert held(bakery) == ["loaf of bread"]


def test_what_is_not_sold_is_named_and_so_is_what_is(bakery):
    from conftest import act
    bakery.set("place", "bakehouse")
    for what in ("anvil", "i999999"):
        c = actions.Ctx(bakery)
        actions.perform(bakery, act("buy", what), c)
        t = " ".join(c.facts)
        assert "You buy nothing" in t and "For sale here: loaf of bread, mutton pie" in t and "999" not in t
    assert bakery.me["coin"] == 500


@pytest.mark.parametrize("buy,eat", [("p:pie", "p:pie"), ("p:pie", "mutton pie"), ("pie", "pie"), ("something to eat", "something to eat"), ("p:pie", "food")])
def test_buy_a_pie_and_eat_it(bakery, buy, eat):
    from conftest import act
    clear_food(bakery)
    bakery.set("place", "bakehouse")
    c = actions.Ctx(bakery)
    actions.perform(bakery, act("buy", buy), c)
    actions.perform(bakery, act("eat", eat), c)
    assert "You finish the" in " ".join(c.facts) and not held(bakery) and bakery.me["hunger"] < 40


def test_whatever_came_to_hand_can_be_given_in_the_same_turn(bakery):
    from conftest import act
    clear_food(bakery)
    bakery.set("place", "bakehouse")
    c = actions.Ctx(bakery)
    actions.perform(bakery, act("buy", "p:pie"), c)
    actions.perform(bakery, act("put_down", "mutton pie"), c)
    assert not held(bakery) and bakery.val("SELECT 1 FROM items WHERE name='mutton pie' AND holder_type='place' AND holder_id='bakehouse' AND qty>0")


def test_nothing_to_eat_does_not_spend_money(bakery):
    from conftest import act
    clear_food(bakery)
    bakery.set("place", "bakehouse")
    c = actions.Ctx(bakery)
    actions.perform(bakery, act("eat", "something to eat"), c)
    assert "You have nothing of that kind" in " ".join(c.facts) and bakery.me["coin"] == 500


def test_the_baker_can_be_spoken_to_by_trade(bakery):
    bakery.set("place", "bakehouse")
    assert actions.person(bakery, "the baker")["id"] == "hetty" and actions.person(bakery, "the queen") is None


def stranger(w):
    """Somebody from elsewhere who has never met the player."""
    w.x("UPDATE npcs SET is_local=0, knows_player=0, place=?, held_until=? WHERE id='hetty'", w.here, w.minute + 900)
    return lambda: "\n".join(b["text"] for b in prompts.npc_messages(w, w.npc("hetty"), "")[1][0]["content"])


def test_a_stranger_does_not_read_the_name_anywhere(bakery):
    w, me = bakery, bakery.me["name"]
    reads = stranger(w)
    actions.record(w, '"Good day. That is a clever oven."', me, "speech", 0)
    actions.record(w, f"{me} sets down a basket.", "", "act", 0)
    assert me not in reads() and "the stranger: " in reads() and "clever oven" in reads()
    w.set("turn", w.turn + 1)  # and not from the older record either
    assert me not in reads() and "the stranger sets down a basket" in reads()
    assert not w.npc("hetty")["knows_player"]


def test_the_name_is_known_once_it_is_said(bakery):
    w, me = bakery, bakery.me["name"]
    reads = stranger(w)
    actions.record(w, f'"I am {me.lower()}, from the woodshop."', me, "speech", 0)
    assert w.npc("hetty")["knows_player"] and f"{me}: " in reads()


def test_the_name_is_known_when_somebody_else_says_it(bakery):
    w = bakery
    stranger(w)
    actions.record(w, f'"Morning, {w.me["name"]}." She nods.', "Odrun Pask", "voice", 0, witnesses=["hetty"])
    assert w.npc("hetty")["knows_player"]


def test_a_name_whispered_to_another_is_not_heard(bakery):
    w = bakery
    stranger(w)
    actions.record(w, f'"I am {w.me["name"]}."', w.me["name"], "speech", 0, quiet_to=["odrun"], witnesses=["hetty", "odrun"])
    assert not w.npc("hetty")["knows_player"]


def test_a_name_that_is_also_a_word(bakery):
    w = bakery
    stranger(w)
    w.set("player", {**w.me, "name": "Will"})
    assert not names.said(w, '"I will take two."') and names.said(w, '"I am Will."')
    assert names.hidden(w, w.npc("hetty"), "They will come. Then Will sat.") == "They will come. Then the stranger sat."


def test_neighbours_of_nine_years_still_know_the_name(world):
    assert names.hidden(world, world.npc("odrun"), world.me["name"]) == world.me["name"]
