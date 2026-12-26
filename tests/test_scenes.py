"""Scenes that read like a story: a look at the place now and then, no gesture or phrase worn thin, and people with business of their own."""
import pytest

from game import config, prompts, schemas
from game.actions import record


def said(w, npc, text, turn):
    w.set("turn", turn)
    record(w, text, npc["name"], "voice", 0)


@pytest.fixture
def shop(world):
    world.set("place", "shop")
    world.x("UPDATE npcs SET place='shop', held_until=? WHERE id='odrun'", world.minute + 900)
    return world


def test_worn_gestures_and_phrases_are_named_and_only_ones_own(world):
    odrun, berta = world.npc("odrun"), world.npc("berta")
    assert prompts.fresh(world, odrun) == []
    for i, t in enumerate(['He turns his whole head. "Ash, I suppose."', '"You could, I suppose." He turns his whole head to Clev.', 'He sets the knife down. "Not that one, I suppose."']):
        said(world, odrun, t, i + 1)
    said(world, berta, 'She wipes the ladle. "Soup."', 4)
    gestures, tired = prompts.worn(world, odrun)
    assert gestures == ["He sets the knife down", "He turns his whole head to Clev", "He turns his whole head"]
    assert "i suppose" in tired and "turns his whole head" in " ".join(tired)
    text = "\n".join(prompts.fresh(world, odrun))
    assert "ladle" not in text and "knife" in text
    assert "Soup" not in text


def test_somebody_who_only_answers_is_nudged_until_they_ask(world, llm):
    odrun = world.npc("odrun")
    r = schemas.Reaction(thought="t", stance="speak", urge=5, addressing="player", manner="", deed="none", deed_ref="", deed_to="", deed_copper=0, own="Whether the glue came.", regard=0)
    for i in range(3):
        said(world, odrun, '"Yes."', i + 1)
    ask = prompts.speak_ask(world, odrun, r, "", False)
    assert "Whether the glue came." in ask and "only given answers" in ask
    said(world, odrun, '"Did the glue come?"', 4)
    assert "only given answers" not in prompts.speak_ask(world, odrun, r, "", False)
    r.own = ""
    assert "On your own mind" not in prompts.speak_ask(world, odrun, r, "", False)


def test_talk_gets_a_look_at_the_place_every_other_turn(shop, play, llm):
    seen = []
    for i in range(6):
        ok, out = play("say @odrun Morning.")
        assert ok
        seen.append("narration_start" in [k for k, _ in out])
    assert seen[-4:] in ([True, False, True, False], [False, True, False, True])
    assert any(prompts.TALK in t for k, t in llm.prompts if k == "speak")


def test_the_look_can_be_turned_off(shop, play, monkeypatch):
    monkeypatch.setattr(config, "GLIMPSE_EVERY", 0)
    for _ in range(4):
        _, out = play("say @odrun Morning.")
        assert "narration_start" not in [k for k, _ in out]
