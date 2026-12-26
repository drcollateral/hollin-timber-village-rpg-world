"""Death is final, the life is written down, and somebody new begins in a world that went on."""
import asyncio
import json
import shutil

import pytest

from game import backup, config, lives, view
from game.db import World
from game.llm import Declined, TurnError


def die(world, play):
    world.set("player", {**world.me, "blood": 99, "wounds": [dict(where="leg", depth=4, how="edge", at=world.minute, dressed=False, care=0, bad=False, healed=0)]})
    world.set("place", "near_coupe")
    world.x("UPDATE npcs SET place='loft', held_until=?", world.minute + 30)
    return play("wait minutes=60")


def test_death_writes_a_life_from_what_was_seen_and_no_more(world, play, llm):
    play("go shop; say @odrun Morning.")
    ok, out = die(world, play)
    assert ok and world.get("dead") and any(k == "epitaph_start" for k, _ in out)
    d = view.state(world)["dead"]
    assert d["life"]["name"] == "Clev" and d["life"]["account"] and d["life"]["stats"]
    ask = llm.prompts[-1][1]
    assert "PRIVATE-THOUGHT" not in ask
    for r in world.all("SELECT objective_truth FROM lore WHERE objective_truth<>''"):
        assert r["objective_truth"] not in ask
    for r in world.all("SELECT text FROM secrets"):
        assert r["text"] not in ask


def test_a_refused_epitaph_still_leaves_a_plain_one(world, play, llm):
    async def no(*a, **k):
        raise Declined()
        yield
    llm.speak = no
    die(world, play)
    assert "Clev" in lives.past(world)[-1]["account"]


def test_somebody_new_knows_nothing_of_it_and_the_world_does(world, play, llm):
    play("go shop; say @odrun Morning.")
    world.set("player", {**world.me, "skills": {**world.me["skills"], "woodwork": 9}})
    die(world, play)
    ground = world.val("SELECT COUNT(*) FROM items WHERE holder_id='near_coupe' AND holder_type='place'")
    with pytest.raises(TurnError):
        play("go shop")
    day = world.minute // 1440
    ok, _ = play("Maren, she/her, hunter, Hollin")
    assert ok and not world.get("dead") and world.me["name"] == "Maren" and world.me["skills"]["woodwork"] == 0 and world.me["skills"]["shooting"] == 2
    assert world.minute // 1440 >= day + 3
    s = view.state(world)
    tabs = {t["id"]: t["entries"] for t in s["journal"]}
    assert not tabs["people"] and not tabs["hearsay"] and len(tabs["before"]) == 1
    assert len(view.log(world)) == 1 and "Morning" not in json.dumps(view.log(world))
    assert world.val("SELECT COUNT(*) FROM items WHERE holder_id='near_coupe' AND holder_type='place'") >= ground - 1 > 0
    assert world.val("SELECT COUNT(*) FROM items WHERE name LIKE '%of Clev'") == 1
    assert not world.val("SELECT COUNT(*) FROM npcs WHERE knows_player=1") and not world.val("SELECT COUNT(*) FROM npcs WHERE epithet='' OR epithet IS NULL")
    llm.prompts.clear()
    world.x("UPDATE npcs SET place='shop', held_until=? WHERE id='odrun'", world.minute + 999)
    play("go shop; say @odrun Is there work?")
    mine = [t for k, t in llm.prompts if k == "Reaction" and "YOU ARE ODRUN" in t.upper()]
    assert mine and "in off the road" in mine[0] and "nine years a neighbour. You know them" not in mine[0] and "Maren" not in mine[0].split("[YOU ARE")[1].split("in off the road")[0].splitlines()[-1]


def test_shop_work_must_be_asked_for(world, play, llm):
    die(world, play)
    play("Maren, she/her, labourer, Hollin")
    world.set("place", "shop")
    world.x("UPDATE npcs SET place='shop', held_until=? WHERE id='odrun'", world.minute + 9999)
    play("work shop minutes=60")
    assert not world.get("wages_due")
    llm.reactions["odrun"] = dict(deed="take_on", deed_to="player")
    play("say @odrun Will you have me?")
    llm.reactions.clear()
    play("work shop minutes=60")
    assert world.get("wages_due") > 0


def test_names_and_words_are_checked(world, play):
    die(world, play)
    for bad in ("Clev, she/her, hunter, Hollin", "Odrun Pask, she/her, hunter, Hollin", "Maren, hunter, Hollin", "Maren, she/her, wizard, Hollin"):
        with pytest.raises(TurnError):
            play(bad)
    assert world.get("dead")


def test_two_deaths_in_a_row(world, play):
    die(world, play)
    play("Maren, she/her, hunter, Hollin")
    die(world, play)
    assert [x["name"] for x in lives.past(world)] == ["Clev", "Maren"]
    play("Tamsin Voy, they/them, pedlar, Hollin")
    assert world.me["name"] == "Tamsin Voy" and len(view.state(world)["journal"][-1]["entries"]) == 2


def test_no_going_back_past_a_death(world, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "WORLD_DB", tmp_path / "world.db")
    backup.ensure()
    for t in range(1, 6):
        world.set("turn", t)
        if t == 3:
            world.set("lives", [dict(name="Clev", turn=3)])
        backup.save(t, "a morning")
    with pytest.raises(RuntimeError, match="cannot be taken back"):
        backup.rewind(3)
    backup.rewind(2)
    assert world.turn == 3  # the open game sees it at once


def test_an_older_world_is_brought_up_to_date(tmp_path):
    p = tmp_path / "old.db"
    old = config.ROOT / "world.db"
    if not old.exists():
        pytest.skip("no shipped world")
    shutil.copy(old, p)
    w = World(p)
    assert w.me["skills"]["fighting"] == 0 and w.me["pronouns"] == "she/her" and w.val("SELECT COUNT(*) FROM beasts") and w.get("shop_hand")
    w.con.close()
    assert World(p).me["skills"]["healing"] == 0
