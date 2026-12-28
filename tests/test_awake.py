"""Somebody who is spoken to wakes, and stays awake while the talk goes on, whatever their plan for the day says."""
import pytest

from game import actions, manifest, sim, view
from game.db import asleep

HAT = "sleeping under his hat"


@pytest.fixture
def napper(world):
    """The baker asleep in the afternoon by their own plan, and the player there."""
    world.set("place", "bakehouse")
    world.set("minute", 1440 + 14 * 60)
    plan = f"6 bakehouse baking; 13 bakehouse {HAT}; 18 bakehouse at supper; 22 bakehouse asleep"
    world.x("UPDATE npcs SET sched=?, rest_sched=?, variants='[]', place='bakehouse', doing=?, held_until=0 WHERE id='hetty'", plan, plan, HAT)
    world.x("UPDATE npcs SET place='shop', held_until=? WHERE id<>'hetty'", world.minute + 9999)
    return world


def rowid(w):
    return w.val("SELECT rowid FROM npcs WHERE id='hetty'")


def doing(w):
    return w.npc("hetty")["doing"]


@pytest.mark.parametrize("words", ["asleep", "asleep by the fire", HAT, "fast asleep", "still asleep upstairs", "in bed", "dozing", "having a nap", "taking a short nap in the sun", "snoring in the chair", "lying asleep on the sacks", "napping", "lying senseless", "dead"])
def test_every_way_of_saying_asleep(words):
    assert asleep(dict(doing=words))


@pytest.mark.parametrize("words", ["", "sweeping the sleeping loft", "sitting by the sleeping child", "putting the children to bed", "sleeping quarters swept out", "napping cloth", "in bedding straw", "at a meal", "lying up, hurt", "deadheading roses", "just woken, and not pleased"])
def test_what_is_not_sleep(words):
    assert not asleep(dict(doing=words))


def test_talk_keeps_somebody_awake_as_it_happened(napper, play, llm):
    """Turn after turn the scene said he slept under his hat, and turn after turn he answered."""
    for i in range(6):
        ok, _ = play(f"say @n{rowid(napper)} Is the oven still warm?")
        assert ok and not asleep(napper.npc("hetty")) and doing(napper) == ("just woken" if i == 0 else "awake, and talking")
        assert HAT not in manifest.scene(napper) and [x for x in view.state(napper)["present"]][0]["doing"] == doing(napper)
        assert HAT not in llm.prompts[-1][1].split("[SCENE MANIFEST")[-1]
    assert napper.val("SELECT COUNT(*) FROM lines WHERE kind='voice'") >= 1


def test_asleep_again_half_an_hour_after_the_last_words(napper, play):
    play(f"say @n{rowid(napper)} Good day")
    sim.advance(napper, 25, "idle", seen=sim.Seen())
    assert not asleep(napper.npc("hetty"))
    sim.advance(napper, 20, "idle", seen=sim.Seen())
    assert doing(napper) == HAT


def test_asleep_again_once_the_player_has_gone(napper, play):
    play(f"say @n{rowid(napper)} Good day")
    play("go yard")
    assert napper.here != "bakehouse"
    sim.advance(napper, 10, "idle", seen=sim.Seen())
    assert doing(napper) == HAT


def test_woken_in_the_night_they_are_not_pleased(napper):
    from conftest import act
    napper.set("minute", 1440 + 23 * 60)
    napper.x("UPDATE npcs SET doing='asleep' WHERE id='hetty'")
    c = actions.Ctx(napper)
    actions.perform(napper, act("say", to=f"n{rowid(napper)}", speech="Wake up"), c)
    assert doing(napper) == "just woken, and not pleased" and "was asleep and wakes" in " ".join(c.facts)


def test_who_is_senseless_or_dead_does_not_wake(napper):
    from conftest import act
    napper.x("UPDATE npcs SET doing='lying senseless', held_until=? WHERE id='hetty'", napper.minute + 360)
    c = actions.Ctx(napper)
    actions.perform(napper, act("say", to=f"n{rowid(napper)}", speech="Wake up"), c)
    sim.keep_company(napper, c.addressed)
    assert doing(napper) == "lying senseless" and napper.npc("hetty")["held_until"] >= napper.minute + 300 and "does not stir" in " ".join(c.facts)


def test_somebody_awake_is_as_they_were(napper, play):
    napper.x("UPDATE npcs SET sched='0 bakehouse kneading dough', rest_sched='0 bakehouse kneading dough', doing='kneading dough' WHERE id='hetty'")
    play(f"say @n{rowid(napper)} Good day")
    assert doing(napper) == "kneading dough" and napper.npc("hetty")["held_until"] <= napper.minute + 15


def test_a_sleeping_shopkeeper_is_said_to_be_asleep(napper):
    from conftest import act
    c = actions.Ctx(napper)
    actions.perform(napper, act("buy", "p:loaf"), c)
    assert "is asleep." in " ".join(c.facts) and "not here" not in " ".join(c.facts)
