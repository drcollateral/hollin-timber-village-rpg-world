"""Plants written down for a village or a town can be looked for there, and only those."""
import pytest

from game import rules


def plant(w, pid, area, tags, looks, months="[]", dc=2):
    w.x("INSERT INTO plants VALUES(?,?,?,?,?,?,'heal',1,0,?)", pid, f"name of {pid}", looks, tags, months, dc, area)


@pytest.fixture
def town(world):
    """The player in the open in a town that has its own tag, by day, and nobody's dice against them."""
    world.x("UPDATE places SET kind='town', indoor=0, tags='[\"river\"]' WHERE id=?", world.here)
    world.set("minute", rules.day(world.minute) * 1440 + 11 * 60)
    me = world.me
    me["skills"]["fieldcraft"] = 10
    world.set("player", me)
    return world


def picked(w):
    return {w.val("SELECT looks FROM plants WHERE id=?", x) for x in w.get("plant", {}).values()}


@pytest.mark.parametrize("kind", ["town", "village"])
def test_looking_for_herbs_finds_the_towns_own_plants(town, play, kind):
    """The player typed: Okay are there any herbs in this place"""
    town.x("UPDATE places SET kind=? WHERE id=?", kind, town.here)
    plant(town, "own", town.here, '["river"]', "a grey leaf on the wall")
    before = town.minute
    ok, out = play("gather")
    assert ok and picked(town) == {"a grey leaf on the wall"} and town.minute >= before + 30
    assert "Nothing grows here" not in str(out)


def test_only_its_own_and_only_in_season(town, play):
    month = rules.date(town, town.minute)[0] + 1
    plant(town, "wild", "", '["river"]', "a weed from anywhere")
    plant(town, "other", "yard" if town.here != "yard" else "green", '["river"]', "a weed from next door")
    plant(town, "late", town.here, '["river"]', "a flower out of season", months=f"[{month % 12 + 1}]")
    plant(town, "dry", town.here, '["moor"]', "a moor thing")
    ok, out = play("gather")
    assert ok and not picked(town)
    assert "Nothing grows here" not in str(town.all("SELECT text FROM lines")) + str(out)  # it has plants, so it is not said to have none


def test_a_town_with_none_and_a_room_stay_as_they_were(town, play):
    plant(town, "wild", "", '["river"]', "a weed from anywhere")
    before = town.minute
    play("gather")
    assert not picked(town) and town.minute == before
    plant(town, "own", town.here, '["river"]', "a grey leaf on the wall")
    town.x("UPDATE places SET indoor=1 WHERE id=?", town.here)
    play("gather")
    assert not picked(town)


def test_hunting_in_a_town_has_not_changed(town):
    from game import wild
    plant(town, "own", town.here, '["river"]', "a grey leaf on the wall")
    assert wild._wild(town) is None
