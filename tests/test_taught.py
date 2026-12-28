"""Hours beside somebody who is showing you how teach by the clock, at any craft and with any teacher, however easy the thing was."""
import pytest

from conftest import act
from game import actions, craft, crafts


@pytest.fixture
def pair(world):
    """The player, new to everything, and one other person."""
    me = world.me
    me["skills"] = {s: 0 for s in me["skills"]}
    me["practice"] = {}
    me["fatigue"] = 0
    world.set("player", me)
    nid = world.val("SELECT id FROM npcs WHERE id<>'odrun' ORDER BY id LIMIT 1")
    world.x("UPDATE npcs SET place='zzz' WHERE id<>?", nid)
    world.x("UPDATE npcs SET place=?,roles='[]',age=40,name='Quill Marsh',held_until=? WHERE id=?", world.here, world.minute + 9999, nid)
    world.set("skilled", {})
    return nid


def sit(w, nid, trade, level, skill, minutes=150, to=True, difficulty="easy"):
    w.x("UPDATE npcs SET trade=? WHERE id=?", trade, nid)
    w.set("makers", {nid: level})
    c = actions.Ctx(w)
    before = w.me["practice"].get(skill, 0)
    actions.perform(w, act("attempt", detail="mending a board", skill=skill, difficulty=difficulty, minutes=minutes, to=f"n{w.val('SELECT rowid FROM npcs WHERE id=?', nid)}" if to else ""), c)
    return round(w.me["practice"].get(skill, 0) - before, 2), " ".join(c.facts)


@pytest.mark.parametrize("trade,skill", [("wood carver", "woodwork"), ("bone carver", "bonework"), ("saddler", "leatherwork"), ("sailmaker", "needlework"), ("potter", "clay and stone"), ("blacksmith", "metalwork"), ("baker", "cooking"),
                                         ("hunter", "fieldcraft"), ("midwife", "healing"), ("sawyer", "timber")])
def test_two_hours_and_a_half_beside_somebody_better(world, pair, trade, skill):
    got, said = sit(world, pair, trade, 5, skill)
    assert (got == 2.5 if skill in crafts.ALL else got >= 2.5) and "beside you and shows you" in said  # at the others one of the day's tries may be worth more than the clock, and the better counts


@pytest.mark.parametrize("trade,skill", [("wood carver", "woodwork"), ("hunter", "fieldcraft"), ("midwife", "healing")])
def test_what_is_too_easy_to_learn_from_alone_still_teaches_beside_a_teacher(world, pair, trade, skill):
    me = world.me; me["skills"][skill] = 4; world.set("player", me)
    assert sit(world, pair, trade, 6, skill, to=False)[0] == 0
    assert sit(world, pair, trade, 6, skill)[0] == 2.5


def test_a_quarter_more_beside_a_master(world, pair):
    got, _ = sit(world, pair, "potter", 8, "clay and stone", 120)
    assert got == 2.5


def test_however_hard_it_is_and_however_it_goes(world, pair):
    assert {sit(world, pair, "saddler", 5, "leatherwork", 60, difficulty=d)[0] for d in ("easy", "ordinary", "extreme")} == {1}


def test_nobody_learns_from_one_who_knows_no_more(world, pair):
    got, said = sit(world, pair, "clerk", 5, "leatherwork")
    assert not got and "knows no more" in said
    me = world.me; me["skills"]["bonework"] = 6; world.set("player", me)
    assert sit(world, pair, "bone carver", 5, "bonework")[0] == 0


def test_alone_or_with_somebody_who_is_not_here_it_is_as_before(world, pair):
    assert sit(world, pair, "saddler", 5, "leatherwork", to=False)[0] == 0
    world.x("UPDATE npcs SET place='zzz' WHERE id=?", pair)
    got, said = sit(world, pair, "saddler", 5, "leatherwork")
    assert not got and "beside you" not in said


def test_a_sleeping_teacher_shows_nobody_anything(world, pair):
    world.x("UPDATE npcs SET doing='asleep' WHERE id=?", pair)
    assert sit(world, pair, "saddler", 5, "leatherwork")[0] == 0


def test_the_teacher_stays_for_as_long_as_it_takes(world, pair):
    world.x("UPDATE npcs SET held_until=0 WHERE id=?", pair)
    start = world.minute
    sit(world, pair, "saddler", 5, "leatherwork")
    assert world.npc(pair)["held_until"] >= start + 150 and world.npc(pair)["place"] == world.here


def test_a_master_of_any_craft_counts_at_the_bench(world, pair):
    world.x("UPDATE npcs SET trade='potter' WHERE id=?", pair)
    world.set("makers", {pair: craft.MASTER})
    assert crafts.beside(world, "clay and stone") and not crafts.beside(world, "metalwork")
