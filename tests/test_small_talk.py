"""Somebody new is met with what is in front of people, not with a favour to do. Wants come out once they have talked a little."""
import pytest

from game import actions, prompts, schemas

HOLD = "Do not ask a favour of them or any work"


@pytest.fixture
def baker(world):
    """A baker from elsewhere who has never met the player, and the player in their shop."""
    world.set("place", "bakehouse")
    world.x("UPDATE npcs SET is_local=0, knows_player=0, place='bakehouse' WHERE id='hetty'")
    world.x("DELETE FROM relations WHERE a='hetty' AND b='player'")
    return world


def think(**k):
    return schemas.Reaction(**{**dict(thought="", stance="speak", urge=6, addressing="player", manner="", deed="none", deed_ref="", deed_to="", deed_copper=0, own="", regard=0), **k})


def told(w, **k):
    n = w.npc("hetty")
    return prompts.react_ask(w, n, ["hetty"]), prompts.speak_ask(w, n, think(**k), "", False)


def talk(w, turns):
    for _ in range(turns):
        w.set("turn", w.turn + 1)
        actions.record(w, '"Fine morning."', w.me["name"], "speech", 0, witnesses=["hetty"])
        actions.record(w, '"It is."', w.npc("hetty")["name"], "voice", 0, witnesses=["hetty"])


def test_a_stranger_is_not_asked_for_favours(baker):
    react, speak = told(baker)
    assert "A favour or a job you would like done is not for now" in react and "a thing you want from them" not in react and HOLD in speak


def test_after_a_few_exchanges_wants_may_come_out(baker):
    talk(baker, prompts.FEW - 1)
    assert HOLD in told(baker)[1]
    talk(baker, 1)
    react, speak = told(baker)
    assert "a thing you want from them" in react and HOLD not in speak


def test_talk_the_player_was_not_there_for_does_not_count(baker):
    for _ in range(6):
        baker.set("turn", baker.turn + 1)
        actions.record(baker, '"More flour."', baker.npc("hetty")["name"], "voice", 0, place="shop", witnesses=["hetty", "colm"])
    assert prompts.exchanges(baker, baker.npc("hetty")) == 0


def test_somebody_who_likes_them_already_may_ask(baker):
    baker.x("INSERT INTO relations(a,b,trust) VALUES('hetty','player',1)")
    assert HOLD not in told(baker)[1]


def test_what_cannot_wait_is_said_at_once(baker):
    speak = told(baker, own="My boy is under the cart.", pressing=True)[1]
    assert HOLD not in speak and "My boy is under the cart." in speak


def test_whoever_asks_for_work_says_what_they_give(baker):
    for turns in (0, prompts.FEW):
        talk(baker, turns)
        assert "say in the same breath what you would give for it, or plainly that you have nothing to give" in told(baker)[1]


def test_a_new_character_is_a_stranger_again(baker):
    talk(baker, prompts.FEW)
    baker.set("life_from", baker.val("SELECT MAX(id) FROM lines"))
    assert HOLD in told(baker)[1]


def test_neighbours_of_nine_years_are_not_strangers(world):
    assert not prompts.new_to_them(world, world.npc("odrun"))


def test_a_neighbour_of_years_is_no_stranger_wherever_that_is(baker):
    """Somebody who began in a local trade has lived beside these people, though not a word has been said since the life began."""
    baker.set("origin", "settled")
    baker.set("neighbours", ["hetty"])
    assert not prompts.new_to_them(baker, baker.npc("hetty")) and not any(HOLD in str(t) for t in told(baker))
    baker.set("neighbours", [])
    assert prompts.new_to_them(baker, baker.npc("hetty"))
